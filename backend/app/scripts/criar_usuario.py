"""Bootstrap de usuário: uso `python -m app.scripts.criar_usuario` dentro do container `api`.

Não existe autorregistro no painel (só Admin gerencia usuários), então o primeiro
Admin precisa ser criado por aqui.
"""

import asyncio
import getpass

from app.core.security import hash_senha
from app.database import SessionLocal
from app.models.usuario import Papel, Usuario


async def main() -> None:
    nome = input("Nome: ").strip()
    email = input("E-mail: ").strip()
    senha = getpass.getpass("Senha: ")
    print(f"Papéis disponíveis: {', '.join(p.value for p in Papel)}")
    papel = Papel(input("Papel: ").strip().upper())

    async with SessionLocal() as db:
        usuario = Usuario(nome=nome, email=email, senha_hash=hash_senha(senha), papel=papel)
        db.add(usuario)
        await db.commit()
        print(f"Usuário {email} criado com papel {papel.value}.")


if __name__ == "__main__":
    asyncio.run(main())
