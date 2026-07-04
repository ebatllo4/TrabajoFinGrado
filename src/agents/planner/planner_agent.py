import sys
import os
import json
import asyncio

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '../../..')))

from spade.agent import Agent
from spade.message import Message
from spade_llm.providers.llm_provider import LLMProvider
from spade_llm.context.context_manager import ContextManager

from src.config import settings
from src.agents.planner.behaviours_planner import EscucharAlertas, EnviarOrdenes

class PlannerAgent(Agent):
    async def setup(self):
        print(f"[Planner] Iniciando Agente Planner...")
        
        self.estado_robot = "NORMAL"
        self.ultima_orden_humana = "Esperando instrucciones"
        self.conv_id = "tfg_mision_master"
        self.ultimo_exito_t = 0
        
        self.system_prompt = """Eres el Cerebro Táctico de un robot JetBot. Tu función es traducir peticiones humanas en una secuencia de objetivos lógicos.

            REGLAS DE CONSTRUCCIÓN DEL PLAN:
            1. ACCIÓN: 'avanzar', 'girar' o 'parar'.
            2. TIPO DE OBJETIVO:
            - 'distancia': Si el usuario especifica cuánto avanzar (ej: "3 metros"). Unidad: 'metros'.
            - 'orientacion': Para rotaciones (ej: "date la vuelta", "gira 180º"). Unidad: 'grados'.
            - 'condicion': Para movimientos que dependen del entorno (ej: "hasta que te choques", "hasta que puedas"). Unidad: 'obstaculo'.
            - 'tiempo': Si el usuario especifica cuánto tiempo dura la acción(ej: "avanza 10 segundos"). Unidad: 'segundos'.

            REGLAS CRÍTICAS DE UNIDADES:
            1. MEDIA VUELTA: Equivale siempre a "accion": "girar", "valor": 180, "unid": "grados".
            2. OBSTÁCULOS: Si el usuario dice "hasta que te choques" o "hasta encontrar algo" o "mientras puedas", usa "tipo": "condicion", "valor": 0, "unid": "obstaculo".
            3. TIEMPO: Si el usuario no da una distancia (ej: "avanza un poco", "muevete"), usa "tipo": "tiempo", "valor": 3, "unid": "segundos". (Usa 3 como valor por defecto).
            
            FORMATO JSON ESTRICTO:
            {
            "plan": [
                {
                "accion": "avanzar" | "girar" | "parar",
                "objetivo": {
                    "tipo": "distancia" | "orientacion" | "condicion" | "tiempo",
                    "valor": <numero_float>,
                    "unid": "metros" | "centimetros" | "grados" | "obstaculo" | "segundos"
                },
                "config": {
                    "velocidad": "lento" | "normal" | "rapido",
                    "direccion": "recto" | "izquierda" | "derecha"
                }
                }
            ]
            }

            EJEMPLOS ESTRICTOS:
            - "avanza mientras puedas": {"plan": [{"accion": "avanzar", "objetivo": {"tipo": "condicion", "valor": 0, "unid": "obstaculo"}, "config": {"velocidad": "normal", "direccion": "recto"}}]}
            - "da media vuelta": {"plan": [{"accion": "girar", "objetivo": {"tipo": "orientacion", "valor": 180, "unid": "grados"}, "config": {"velocidad": "normal", "direccion": "izquierda"}}]}"""
        
        self.provider = LLMProvider.create_ollama(
            model=settings.OLLAMA_MODEL, 
            base_url=settings.OLLAMA_BASE_URL, 
            temperature=settings.LLM_TEMPERATURE
        )
        
        self.add_behaviour(EscucharAlertas())
        self.add_behaviour(EnviarOrdenes())

    async def razonar_con_llm(self, prompt_text: str) -> str:
        context = ContextManager(system_prompt=self.system_prompt)
        msg_in = Message()
        msg_in.body = prompt_text
        context.add_message(msg_in, conversation_id=self.conv_id)
        
        try:
            # Parseo respuesta LLM (a json)
            respuesta_texto = await self.provider.get_response(context=context)
            if respuesta_texto:
                inicio = respuesta_texto.find('{')
                fin = respuesta_texto.rfind('}') + 1
                if inicio != -1 and fin != 0:
                    json_candidato = respuesta_texto[inicio:fin]
                    try:
                        datos = json.loads(json_candidato)
                        if "plan" in datos:
                            return json_candidato
                    except json.JSONDecodeError:
                        print(f"[Planner] JSON mal formado, reintentando limpieza...")
            
            print(f"[Error] Respuesta no válida del LLM: {respuesta_texto[:50]}...")
            return None
                
        except Exception as e:
            print(f"[Error Ollama]: {e}")
            return None

if __name__ == "__main__":
    async def main():
        agent = PlannerAgent(settings.PLANNER_JID, settings.PLANNER_PWD)
        await agent.start()
        try:
            while True:
                await asyncio.sleep(1)
        except KeyboardInterrupt:
            await agent.stop()       

    asyncio.run(main())