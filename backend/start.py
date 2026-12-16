import getpass
import threading
import webbrowser
import uvicorn
from .db import account, engine, migrate, users, select

migrate()
with engine.begin() as c:
    if not c.scalar(select(users.c.id)):
        print("Primeiro acesso | Crie o administrador local do Achadinho da Bi.")
        while True:
            name = input("Usuário: ")
            pw = getpass.getpass("Senha de pelo menos 10 caracteres: ")
            if pw != getpass.getpass("Repita a senha: "):
                print("As senhas não coincidem.")
                continue
            try:
                account(c, name, pw, "Administrador")
                break
            except ValueError as e:
                print(e)
        del pw
server = uvicorn.Server(uvicorn.Config("backend.main:app", host="127.0.0.1", port=8080))


def launch():
    import time

    for _ in range(30):
        if server.started:
            webbrowser.open("http://127.0.0.1:8080")
            return
        time.sleep(0.2)


threading.Thread(target=launch, daemon=True).start()
server.run()
