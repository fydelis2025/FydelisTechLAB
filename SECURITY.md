# Segurança do FydelisLab

O FydelisLab é ensino para fins de estudo, defesa e compreensão de segurança.
Não é ensino para hackear, invadir ou prejudicar terceiros.

## Regras do projeto

- Nenhum comando do aluno é executado no servidor: os terminais
  (fydelterm, PowerShell, MikroTik e Fortinet) são simulados.
- Respostas corretas nunca são enviadas ao navegador.
- Banco de produção somente no Supabase, com Row Level Security ligado em
  todas as tabelas e nenhuma política pública.
- A chave `service_role` do Supabase vive só no servidor/Fly secrets.
  Nunca no GitHub, nunca no HTML/JS, nunca em conversa.
- Senhas de usuários são guardadas com hash PBKDF2; eventos de segurança e
  auditoria nunca registram senha, hash, chave ou resposta correta.
- Emissão manual de certificado exige motivo e fica registrada como manual.
- Remoção de usuário anonimiza a conta, revoga certificados e preserva a
  auditoria.

## Achou uma falha?

Não explore dados de terceiros. Avise o mantenedor pelo canal do projeto,
com passos para reproduzir em laboratório próprio, sem publicar segredo,
dado pessoal ou acesso de outra pessoa.
