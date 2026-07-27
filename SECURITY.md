# Política de segurança

Não publique segredos, tokens, chaves privadas, credenciais de banco ou arquivos `.env` no repositório.

Em produção:

- use senhas e chaves geradas aleatoriamente;
- mantenha PostgreSQL e Redis sem portas públicas;
- use HTTPS obrigatório;
- armazene arquivos em S3/R2 privado quando o conteúdo não for público;
- rotacione credenciais após qualquer suspeita de exposição;
- aplique migrations e backups antes de cada release;
- mantenha logs sem dados sensíveis, senhas, tokens ou conteúdo integral de pagamento.

Vulnerabilidades devem ser reportadas de forma privada ao responsável técnico do projeto.
