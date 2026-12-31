# Relatório de testes — FydelisLab Web 3.1

Executado no modo local (SQLite), sem credenciais reais, nada publicado,
nenhum deploy:

```bash
.venv/bin/python -m pytest tests -q
# 21 passed
```

## Cobertura

1. Landing profissional e posicionamento: estudo/defesa, não ensinar a
   hackear, acolhimento ao iniciante, trilhas, certificado, áudio e
   contagem 23 módulos/91 exercícios.
2. Cadastro exige termo; logado nunca cai em cadastro/login; painel retoma
   de onde parou com nota de desempenho separada do progresso (acertos/tentativas no que já foi feito; cenário da captura: 4 concluídos, 600 XP, 1 erro = 8,0), XP, revisão opcional e próximo passo.
3. **Painel moderno**: cards de módulos, busca, filtros por trilha/nível/
   estado, barras de progresso, estados a começar/em andamento/concluído,
   versão 3.1 e contagem no topo e no rodapé.
4. **Migração do banco antigo de 9 exercícios**: banco local antigo migra
   para 23 módulos/91 exercícios/9 modelos de certificado, preservando
   usuário, progresso, certificado e título editado pelo professor; texto
   reconhecido do seed antigo é atualizado.
5. Terminais simulados por trilha: fydelterm (Linux), PowerShell
   (Windows/AD DS), MikroTik e Fortinet no avançado, Office/conceito guiado;
   resposta conferida no servidor, sem vazar no HTML e sem shell real.
6. Currículo completo: Linux, Windows, Redes básico/intermediário/avançado,
   AD DS, Office/Macros defensivas, MikroTik, Fortinet, fundamentos,
   virtualização, backup, SQL, Python defensivo, SOC/forense, nuvem/MFA,
   LGPD e glossário editável.
7. Certificado/badge: emissão automática por modelo de nível/trilha,
   verificação pública sem e-mail, badge 1080×1080, 1080×1920 e 1200×630,
   legenda, links sociais e Open Graph/Twitter.
8. **Admin de conteúdo**: CRUD de dificuldades, módulos, exercícios/provas,
   modelos de certificado e glossário; exportação/importação JSON protegida.
9. **Admin de usuários e segurança**: aluno recebe 403; admin busca usuário,
   bloqueia (sessão ativa cai e novo login é recusado), desbloqueia, remove
   só com confirmação REMOVER + motivo (anonimiza e preserva auditoria) e
   não rebaixa o último admin. Login falho, bloqueio e ações admin aparecem
   na análise de intrusão; exportação CSV/JSON só para admin, sem senha/hash.
10. **SQL Supabase separado**: `01-tabelas.sql` com RLS nas 12 tabelas e
    nenhuma política pública; `02-inserts.sql` com 23 módulos, 91
    exercícios, 9 modelos e 20 termos, idempotente, sem conta demo, senha
    ou dado pessoal; `schema.sql` completo equivalente.
11. **Prova clara e celebração**: objetivo/situação/passo/formato, terminal
    já aberto, permissão reescrita sem vazar resposta, XP contabilizado,
    parabéns, próximo exercício; vídeo do admin sem autoplay e com transcrição.
12. **Progressão merecida e anti-manipulação**: Básico/Intermediário/Avançado
    separados, módulos futuros ocultos no HTML, URL direta/POST forjado/
    fora de ordem barrados no servidor e registrados, exceção admin auditada.
13. **Programação e pentest autorizado**: Assembly/C/C++ do básico ao
    avançado, disassembler, método de pentest com escopo/autorização/evidência/
    relatório/correção/reteste, sem receita de ataque.
14. Healthcheck `/saude` com versão/contagem e cabeçalhos de segurança.

## Capturas conferidas visualmente

Geradas do app local real, em `exemplos/`:

- `captura-inicio.png` — landing com logo, contagem e regra da casa.
- `captura-painel.png` — nota, continuar de onde parou e versão/contagem.
- `captura-prova-clara.png` — objetivo simples e fydelterm já aberto.
- `captura-celebracao.png` — parabéns, XP, nota/progresso e próximo exercício.
- `captura-admin.png` — ações do admin e cards de módulos.
- `badge-exemplo-quadrado.png`, `badge-exemplo-story.png` e
  `badge-exemplo-link.png` — badge nos três formatos, sem texto estourando.

## Acessibilidade conferida

Áudio pt-BR completo, teclado, skip link, foco visível, labels, tabelas com
cabeçalho no admin, `aria-live`, contraste forte, fonte ampliável, botões
grandes, responsivo, redução de movimento e certo/errado em texto.

Não testado aqui: Supabase real, GitHub real e Fly.io real — dependem das
contas/credenciais de Adiel. Nada foi publicado, nenhum repositório criado,
nenhum push e nenhum deploy.
