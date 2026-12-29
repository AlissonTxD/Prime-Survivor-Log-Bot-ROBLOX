from time import sleep

from src.core.services.ctypes_services import CtypesServices

ctypes_service = CtypesServices()

while True:
    sleep(3)
    ctypes_service.press("l", hold=0.1)