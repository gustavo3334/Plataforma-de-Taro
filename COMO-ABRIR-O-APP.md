# Como abrir o Oráculos com Keli Kali — Front + Backend

Nesta versão o FastAPI serve o próprio front-end. Você não precisa abrir `/docs` para usar o aplicativo.

## macOS

No Terminal, dentro da pasta do projeto:

```bash
chmod +x INICIAR-MAC.command
./INICIAR-MAC.command
```

O script:

1. usa/cria Python 3.12;
2. ativa `.venv`;
3. instala dependências somente quando necessário;
4. cria `.env` local;
5. aplica migrations;
6. executa o seed;
7. sobe o FastAPI;
8. aguarda o health check;
9. abre automaticamente `http://127.0.0.1:8000/app/`.

## Endereços

- Aplicativo: `http://127.0.0.1:8000/app/`
- API: `http://127.0.0.1:8000/api/v1`
- Swagger: `http://127.0.0.1:8000/docs`

O front usa `/api/v1` no mesmo domínio, portanto login, cadastro, perfil, jornada, pedidos, agenda, conteúdos e demais módulos integrados usam o backend sem precisar de Live Server.

## Encerrar

No terminal que está executando o projeto:

```text
Control + C
```
