import asyncio
import json
from spade.behaviour import CyclicBehaviour

class EjecutorPlan(CyclicBehaviour):
    def __init__(self):
        super().__init__()
        self.plan_en_cola = None
        self.ejecutando = False
        self.RADIO_RUEDA = 0.0299
        self.DISTANCIA_RUEDAS = 0.11165

    async def run(self):
        if not self.ejecutando:
            try:
                msg = await self.receive(timeout=0.1)
                if msg:
                    data = json.loads(msg.body)
                    self.plan_en_cola = data.get("plan", [])
                    print(f"[DEBUG] Plan cargado en cola: {len(self.plan_en_cola)} pasos.")
            except Exception as e:
                print(f"[ERROR JSON] {e}")

        if self.plan_en_cola and not self.ejecutando:
            self.ejecutando = True
            try:
                await self.procesar_plan(self.plan_en_cola)
            except Exception as e:
                print(f"[CRITICAL] Error en ejecucion: {e}")
            finally:
                self.plan_en_cola = None
                self.ejecutando = False

    async def procesar_plan(self, plan):
        print(f"[CONTROLLER] Procesando plan de {len(plan)} pasos")
        for i, paso in enumerate(plan):
            print(f"Paso {i+1}: {paso}")
            accion = paso.get("accion")
            obj = paso.get("objetivo", {})
            cfg = paso.get("config", {})
            
            # Objetivo
            tipo = obj.get("tipo", "distancia")
            valor = float(obj.get("valor", 0))
            if tipo == "distancia":
                unidad = obj.get("unid", "metros")
            elif tipo == "orientacion":
                unidad = obj.get("unid", "grados")
            elif tipo == "tiempo":
                unidad = obj.get("unid", "segundos")
            else:
                unidad = obj.get("unid")

            # Config
            velocidad = cfg.get("velocidad", "normal")
            if accion == "recto":
                direccion = cfg.get("direccion", "recto")
            else:
                direccion = cfg.get("direccion", "derecha")

            print(f"[PASO {i+1}] {accion} {valor} {unidad}, {direccion} y {velocidad}")

            if accion == "avanzar":
                await self.bucle_avanzar(unidad, valor, velocidad, direccion)
            elif accion == "girar":
                await self.bucle_giro(unidad, valor, velocidad, direccion) 
            
            self.detener()

    def obtener_distancia_lidar(self):
        try:
            if not hasattr(self.agent, 'lidar') or self.agent.lidar is None:
                return 1.0                
            lecturas = self.agent.lidar.getRangeImage()            
            if lecturas is None or len(lecturas) == 0:
                return 2.0                
            mid = len(lecturas) // 2
            dist = lecturas[mid]            
            if dist == float('inf') or dist is None or dist != dist:
                return 3.0                
            return dist
        except Exception as e:
            return 4.0

    def aplicar_velocidad(self, pwm, direccion):
        v_rad = (pwm / 100.0) * 10.0
        
        if direccion == "derecha":
            self.agent.left_motor.setVelocity(v_rad)
            self.agent.right_motor.setVelocity(v_rad * 0.7) 
        elif direccion == "izquierda":
            self.agent.left_motor.setVelocity(v_rad * 0.7)
            self.agent.right_motor.setVelocity(v_rad)
        else: # recto
            self.agent.left_motor.setVelocity(v_rad)
            self.agent.right_motor.setVelocity(v_rad)
        
        return v_rad   

    async def bucle_avanzar(self, unidad, valor, velocidad, direccion):
        recorrido_total = 0.0
        tiempo_total = 0.0
        contador = 0
        
        es_meta_tiempo = unidad in ["segundos", "s"]
        es_meta_obstaculo = unidad == "obstaculo"
        objetivo = 999.0 if es_meta_obstaculo else (valor / 100.0 if unidad == "centimetros" else valor) #Por ajustar
        
        while True:
            # 1. Percepción
            dist_frontal = self.obtener_distancia_lidar()

            if dist_frontal < 0.35 and es_meta_obstaculo: 
                print(f"[INFO] Obstáculo detectado a {dist_frontal:.2f}m. Objetivo alcanzado.")
                break

            # 2. Freno de emergencia
            if dist_frontal < 0.25:
                print("[ALERTA] Obstáculo detectado. Parando.")
                break

            # 3. Decisión 
            if contador % 3 == 0:
                pwm = self.agent.fuzzy.calcular_pwm(dist_frontal, velocidad)
            
            # 4. Actuacion
            v_rad_actual = self.aplicar_velocidad(pwm, direccion)

            # 5. Sincronización Física
            loop = asyncio.get_event_loop()
            result = await loop.run_in_executor(None, self.agent.robot.step, self.agent.timestep)
            if result == -1: break

            # 6. Actualizar Contadores
            dt = self.agent.timestep / 1000.0
            tiempo_total += dt
            
            # Odometria (v * t * radio * corrección)
            recorrido_total += (v_rad_actual * self.RADIO_RUEDA) * dt

            # 7. Logica de parada
            if es_meta_tiempo:
                if tiempo_total >= objetivo: break
            else:
                if recorrido_total >= objetivo: break

            if contador % 20 == 0:
                print(f"[STATUS] T: {tiempo_total:.1f}s | D: {recorrido_total:.2f}m")
            
            contador += 1
            await asyncio.sleep(0.01)

        print(f"[STATUS FINAL] T: {tiempo_total:.1f}s | D: {recorrido_total:.2f}m")

    async def bucle_giro(self, unidad, valor, velocidad, direccion): 
        # 1. Conversion de unidades a radianes
        meta_radianes = valor * (3.14159 / 180.0) if unidad == "grados" else valor
        
        sentido = 1 if direccion == "derecha" else -1
        angulo_girado = 0.0
        contador = 0
        pwm_giro = 30.0 

        print(f"[RUN-GIRO] {valor} {unidad} hacia {direccion} ({velocidad})")

        while angulo_girado < meta_radianes:
            # 2. Percepcion 
            lecturas = self.agent.lidar.getRangeImage()
            if lecturas:
                indice_interes = len(lecturas) - 1 if direccion == "izquierda" else 0
                dist_obstaculo = lecturas[indice_interes]
                if dist_obstaculo == float('inf') or dist_obstaculo is None: dist_obstaculo = 2.0
            else:
                dist_obstaculo = 2.0

            # 3. Freno de seguridad en giro
            if dist_obstaculo < 0.12:
                print(f"[ALERTA GIRO] Colisión lateral inminente a {dist_obstaculo:.2f}m")
                break

            # 4. Fuzzy para la velocidad de rotacion
            if contador % 3 == 0:
                pwm_giro = self.agent.fuzzy.calcular_pwm(dist_obstaculo, velocidad)
            
            # 5. Actuacion
            v_rad = (pwm_giro / 100.0) * 8.0 
            self.agent.left_motor.setVelocity(v_rad * sentido)
            self.agent.right_motor.setVelocity(v_rad * -sentido)

            # 6. Sincronizacion
            loop = asyncio.get_event_loop()
            if await loop.run_in_executor(None, self.agent.robot.step, self.agent.timestep) == -1:
                break
            
            # 7. Odometría Angular
            dt = self.agent.timestep / 1000.0
            vel_angular_robot = (2.0 * v_rad * self.RADIO_RUEDA) / self.DISTANCIA_RUEDAS
            angulo_girado += vel_angular_robot * dt

            contador += 1
            await asyncio.sleep(0.01)

        print(f"[GIRO] Finalizado.")
        
    def detener(self):
        self.agent.left_motor.setVelocity(0)
        self.agent.right_motor.setVelocity(0)
        print("[SISTEMA] Motores detenidos")