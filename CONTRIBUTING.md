# Como contribuir

1. Rode local em modo demonstração e os testes antes de propor mudança:
   `python -m pytest tests -q`.
2. Conteúdo novo entra pelo painel admin/banco quando possível; seed novo
   precisa de chave estável e SQL idempotente equivalente.
3. Segurança sempre defensiva: estudo, laboratório simulado e consentimento.
   Sem payload, receita de ataque, bypass ou abuso de AD/MikroTik/Fortinet.
4. Acessibilidade é requisito: áudio, teclado, leitor de tela, contraste e
   fonte ampliável não podem regredir.
5. Nunca envie `.env`, banco local, chave, senha, certificado pessoal ou
   dado pessoal em commit, issue ou pull request.
