# Correções da versão v4

- Corrige criação do `.venv` com `uv` para incluir `pip` (`uv venv --seed`).
- Detecta automaticamente um `.venv` Python 3.12 sem `pip` e o recria.
- Corrige `CORS_ORIGINS` e `TRUSTED_HOSTS` para o formato JSON esperado pelo Pydantic Settings.
- Mantém a abertura automática do front em `http://127.0.0.1:8000/app/`.

No Mac:

```bash
chmod +x INICIAR-MAC.command
./INICIAR-MAC.command
```
