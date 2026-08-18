from fastapi import Depends, HTTPException, status

from app.api.deps import get_current_user
from app.models.usuario import Papel, Usuario


def require_papel(*papeis_permitidos: Papel):
    async def checker(usuario: Usuario = Depends(get_current_user)) -> Usuario:
        if usuario.papel not in papeis_permitidos:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Sem permissão para esta ação")
        return usuario

    return checker
