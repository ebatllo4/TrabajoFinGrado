import json
import asyncio
import time
from spade.behaviour import CyclicBehaviour
from spade.message import Message
from src.config import settings

class EscucharAlertas(CyclicBehaviour):
    async def run(self):
        msg = await self.receive(timeout=1)
        if msg:
            try:
                data = json.loads(msg.body)
                
                # Objetivo logrado
                if data.get("status") == "objetivo_logrado":
                    print("[Planner] Objetivo cumplido. Ignorando alertas próximas.")
                    self.agent.ultimo_exito_t = time.time()
                    return

                # Emergencia
                if data.get("status") == "excepcion":
                    if time.time() - self.agent.ultimo_exito_t < 3.0:
                        return

                    print(f"[Planner] Emergencia detectada: {data.get('creencia_local')}")
                    self.agent.estado_robot = "EMERGENCIA"
                    prompt = f"Hay un {data.get('creencia_local')}. Genera plan lento de esquiva."
                    orden_json = await self.agent.razonar_con_llm(prompt)
                    if orden_json:
                        msg_out = Message(to=settings.CONTROLLER_JID)
                        msg_out.body = orden_json
                        await self.send(msg_out)
            except: pass

class EnviarOrdenes(CyclicBehaviour):
    async def run(self):
        escenario = await asyncio.to_thread(input, "\n Orden: ")
        if escenario.lower() == "salir":
            self.kill(); return

        self.agent.ultima_orden_humana = escenario
        orden_json = await self.agent.razonar_con_llm(escenario)
        if orden_json:
            print("\n" + "="*50)
            print("[PLANNER - RAZONAMIENTO LLM]")
            try:
                plan_limpio = json.loads(orden_json)
                print(json.dumps(plan_limpio, indent=4)) 
            except:
                print(f"Contenido crudo: {orden_json}")
            print("="*50 + "\n")

            msg_out = Message(to=settings.CONTROLLER_JID)
            msg_out.body = orden_json
            await self.send(msg_out)