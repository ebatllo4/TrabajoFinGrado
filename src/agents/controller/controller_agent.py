import sys
import os
import asyncio
from spade.agent import Agent

# 1. Configuracion de rutas del proyecto
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '../../..')))

from src.logic.fuzzy_engine import RobotFuzzyEngine
from src.agents.controller.behaviours_controller import EjecutorPlan
from src.config import settings

class ControllerAgent(Agent):
    async def setup(self):
        print(f"[Controller] Iniciando Agente Controller")
        
        # 2. Configuracion de rutas de Webots 
        ruta_webots = "/usr/local/webots/lib/controller/python"
        if ruta_webots not in sys.path:
            sys.path.append(ruta_webots)        
        os.environ['WEBOTS_HOME'] = "/usr/local/webots"

        # IP (con networkingMode=mirrored, sinos falla)
        os.environ['WEBOTS_CONTROLLER_URL'] = "tcp://127.0.0.1:1234"
        os.environ['WEBOTS_ROBOT_NAME'] = "JetBot"

        try:
            from controller import Robot
            self.robot = Robot()
            self.timestep = int(self.robot.getBasicTimeStep())

            self.lidar = self.robot.getDevice('lidar')
            self.lidar.enable(self.timestep)
            
            # "Calenamiento" sensor (sinos falla)
            for _ in range(5):
                self.robot.step(self.timestep)

            self.left_motor = self.robot.getDevice('left_wheel_hinge')
            self.right_motor = self.robot.getDevice('right_wheel_hinge')
            
            self.left_motor.setPosition(float('inf'))
            self.right_motor.setPosition(float('inf'))
            self.left_motor.setVelocity(0.0)
            self.right_motor.setVelocity(0.0)
            
            print("[Controller] Conexión establecida correctamente.")
            
        except Exception as e:
            print(f"[Controller] Error al conectar: {e}")
            return

        self.fuzzy = RobotFuzzyEngine()
        self.alerta_enviada = False
        
        self.add_behaviour(EjecutorPlan())

if __name__ == "__main__":
    async def main():
        agent = ControllerAgent(settings.CONTROLLER_JID, settings.CONTROLLER_PWD)
        await agent.start()
        try:
            while True: await asyncio.sleep(1)
        except KeyboardInterrupt: await agent.stop()
            
    asyncio.run(main())