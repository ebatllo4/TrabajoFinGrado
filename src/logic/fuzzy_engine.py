import numpy as np
import skfuzzy as fuzz
from skfuzzy import control as ctrl

class RobotFuzzyEngine:
    def __init__(self):
        
        # Distancia: 0 a 2.0 metros (Lidar)
        self.distancia = ctrl.Antecedent(np.arange(0, 2.1, 0.1), 'distancia')
        # Orden del usr: 0 a 10
        self.orden_vel = ctrl.Antecedent(np.arange(0, 11, 1), 'orden_vel')
        # Salida PWM: 0 a 100%
        self.pwm_motor = ctrl.Consequent(np.arange(0, 101, 1), 'pwm_motor')

        # 1. Ajuste de pertenencia: Solapamientos más suaves y amplios
        self.distancia['muy_cerca'] = fuzz.trimf(self.distancia.universe, [0, 0, 0.5])
        self.distancia['cerca'] = fuzz.trimf(self.distancia.universe, [0.2, 0.6, 1.0])
        self.distancia['media'] = fuzz.trimf(self.distancia.universe, [0.6, 1.0, 1.5])
        self.distancia['lejos'] = fuzz.smf(self.distancia.universe, 1.0, 2.0)

        # La velocidad ya tenía un solapamiento decente, pero lo ajustamos ligeramente
        self.orden_vel['muy_lento'] = fuzz.trimf(self.orden_vel.universe, [0, 0, 3])
        self.orden_vel['lento'] = fuzz.trimf(self.orden_vel.universe, [1, 3, 5])
        self.orden_vel['normal'] = fuzz.trimf(self.orden_vel.universe, [3, 5, 8])
        self.orden_vel['medianamente_rapido'] = fuzz.trimf(self.orden_vel.universe, [6, 8, 10])
        self.orden_vel['rapido'] = fuzz.trimf(self.orden_vel.universe, [8, 10, 10])

        # 2. Ajuste PWM: Bases más anchas para evitar cortes abruptos en la defusificación
        self.pwm_motor['muy_bajo'] = fuzz.trimf(self.pwm_motor.universe, [0, 0, 30])
        self.pwm_motor['bajo'] = fuzz.trimf(self.pwm_motor.universe, [10, 35, 60])
        self.pwm_motor['medio'] = fuzz.trimf(self.pwm_motor.universe, [30, 60, 90])
        self.pwm_motor['alto'] = fuzz.trimf(self.pwm_motor.universe, [60, 100, 100])

        # 3. Reglas optimizadas: Uso de OR (|) para combinar condiciones lógicas similares
        # Esto genera una superficie mucho más continua al evitar zonas muertas.
        rules = [
            # Prioridad de seguridad absoluta
            ctrl.Rule(self.distancia['muy_cerca'] | self.orden_vel['muy_lento'], self.pwm_motor['muy_bajo']),
            
            # Frenado progresivo y velocidades bajas
            ctrl.Rule(
                (self.distancia['cerca'] & (self.orden_vel['normal'] | self.orden_vel['lento'])) |
                (self.distancia['media'] & self.orden_vel['lento']) |
                (self.distancia['lejos'] & self.orden_vel['lento']), 
                self.pwm_motor['bajo']
            ),
            
            # Velocidades de crucero e interpolaciones medias
            ctrl.Rule(
                (self.distancia['cerca'] & (self.orden_vel['rapido'] | self.orden_vel['medianamente_rapido'])) |
                (self.distancia['media'] & (self.orden_vel['normal'] | self.orden_vel['medianamente_rapido'])) |
                (self.distancia['lejos'] & self.orden_vel['normal']),
                self.pwm_motor['medio']
            ),
            
            # Camino libre y órdenes de alta velocidad
            ctrl.Rule(
                (self.distancia['media'] & self.orden_vel['rapido']) |
                (self.distancia['lejos'] & (self.orden_vel['rapido'] | self.orden_vel['medianamente_rapido'])),
                self.pwm_motor['alto']
            )
        ]

        self.control_sys = ctrl.ControlSystem(rules)
        self.simulador = ctrl.ControlSystemSimulation(self.control_sys)
        
        self.labels_map = {
            "muy_lento": 1, "lento": 3, "normal": 5, 
            "medianamente_rapido": 8, "rapido": 10
        }

    def calcular_pwm(self, dist_val, etiqueta_llm):
        try:
            val_vel = self.labels_map.get(etiqueta_llm.lower(), 5)
            
            self.simulador.input['distancia'] = dist_val
            self.simulador.input['orden_vel'] = val_vel
            
            self.simulador.compute()
            pwm_resultado = self.simulador.output['pwm_motor']
            
            return pwm_resultado
        except Exception as e:
            return 0.0  