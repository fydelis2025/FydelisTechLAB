-- FydelisLab Web 3.1 — PARTE 1/2: TABELAS (rode primeiro no Supabase)
-- SQL Editor do Supabase -> cole este arquivo inteiro -> Run.
-- Idempotente: rodar de novo não apaga dados nem progresso.
-- Depois rode 02-inserts.sql. Alternativa: rodar schema.sql completo.
-- RLS ligado e nenhuma política pública: só o backend com service-role acessa.

create table if not exists public.fyd_usuarios (
  id uuid primary key,
  nome text not null check (char_length(nome) between 2 and 80),
  email text not null unique check (position('@' in email) > 1),
  senha_hash text not null,
  papel text not null default 'aluno' check (papel in ('aluno','admin')),
  ativo boolean not null default true,
  criado_em timestamptz not null default now()
);
create table if not exists public.fyd_dificuldades (
  id uuid primary key, nome text not null,
  descricao text not null default '', ordem int not null default 1,
  ativo boolean not null default true
);
create table if not exists public.fyd_modulos (
  id uuid primary key, titulo text not null,
  descricao text not null default '',
  dificuldade_id uuid not null references public.fyd_dificuldades(id),
  ordem int not null default 1, ativo boolean not null default true,
  trilha text not null default ''
);
create table if not exists public.fyd_exercicios (
  id uuid primary key,
  modulo_id uuid not null references public.fyd_modulos(id),
  dificuldade_id uuid not null references public.fyd_dificuldades(id),
  ordem int not null default 1, titulo text not null,
  enunciado text not null, resposta_esperada text not null,
  alternativas jsonb not null default '[]'::jsonb,
  dica text not null default '', explicacao text not null default '',
  xp int not null default 150 check (xp >= 0),
  ativo boolean not null default true,
  saida_simulada text not null default '',
  terminal_tipo text not null default 'fydelterm'
    check (terminal_tipo in ('fydelterm','powershell','mikrotik','fortinet','comum','disassembler'))
);
create table if not exists public.fyd_progresso (
  id uuid primary key,
  usuario_id uuid not null references public.fyd_usuarios(id) on delete cascade,
  exercicio_id uuid not null references public.fyd_exercicios(id) on delete cascade,
  xp_ganho int not null default 0, concluido_em timestamptz not null default now(),
  unique (usuario_id, exercicio_id)
);
create table if not exists public.fyd_tentativas (
  id uuid primary key,
  usuario_id uuid not null references public.fyd_usuarios(id) on delete cascade,
  exercicio_id uuid not null references public.fyd_exercicios(id) on delete cascade,
  acertou boolean not null default false,
  criado_em timestamptz not null default now()
);
create table if not exists public.fyd_modelos_certificado (
  id uuid primary key, titulo text not null,
  texto text not null default '', cor text not null default '#39ff8e',
  dificuldade_id uuid references public.fyd_dificuldades(id),
  trilha text not null default '',
  criterio_tipo text not null default 'nivel'
    check (criterio_tipo in ('nivel','trilha')),
  criterio_percentual int not null default 100
    check (criterio_percentual between 1 and 100),
  ordem int not null default 1, ativo boolean not null default true
);
create table if not exists public.fyd_certificados (
  id uuid primary key,
  usuario_id uuid not null references public.fyd_usuarios(id) on delete cascade,
  dificuldade_id uuid references public.fyd_dificuldades(id),
  modelo_id uuid references public.fyd_modelos_certificado(id),
  trilha text not null default '',
  origem text not null default 'automatico'
    check (origem in ('automatico','manual')),
  motivo_manual text not null default '',
  emitido_por text not null default '',
  codigo text not null unique, emitido_em timestamptz not null default now()
);
-- Migração de projeto antigo: colunas novas sem perder progresso.
alter table public.fyd_modulos add column if not exists trilha text not null default '';
alter table public.fyd_exercicios add column if not exists saida_simulada text not null default '';
alter table public.fyd_exercicios add column if not exists terminal_tipo text not null default 'fydelterm';
-- Modelos de certificado e emissão manual registrada (FydelisLab 3.1).
create table if not exists public.fyd_modelos_certificado (
  id uuid primary key, titulo text not null,
  texto text not null default '', cor text not null default '#39ff8e',
  dificuldade_id uuid references public.fyd_dificuldades(id),
  trilha text not null default '',
  criterio_tipo text not null default 'nivel'
    check (criterio_tipo in ('nivel','trilha')),
  criterio_percentual int not null default 100
    check (criterio_percentual between 1 and 100),
  ordem int not null default 1, ativo boolean not null default true
);
alter table public.fyd_certificados add column if not exists modelo_id uuid references public.fyd_modelos_certificado(id);
alter table public.fyd_certificados add column if not exists trilha text not null default '';
alter table public.fyd_certificados add column if not exists origem text not null default 'automatico';
alter table public.fyd_certificados add column if not exists motivo_manual text not null default '';
alter table public.fyd_certificados add column if not exists emitido_por text not null default '';
alter table public.fyd_certificados alter column dificuldade_id drop not null;
alter table public.fyd_certificados drop constraint if exists fyd_certificados_usuario_id_dificuldade_id_key;
create unique index if not exists fyd_certificados_usuario_modelo_idx
  on public.fyd_certificados(usuario_id, modelo_id) where modelo_id is not null;

alter table public.fyd_usuarios enable row level security;
alter table public.fyd_dificuldades enable row level security;
alter table public.fyd_modulos enable row level security;
alter table public.fyd_exercicios enable row level security;
alter table public.fyd_progresso enable row level security;
alter table public.fyd_tentativas enable row level security;
alter table public.fyd_certificados enable row level security;
alter table public.fyd_modelos_certificado enable row level security;
-- Sem políticas públicas de propósito: anon/authenticated não leem nada.

create index if not exists fyd_exercicios_modulo_idx on public.fyd_exercicios(modulo_id, ordem);
create index if not exists fyd_progresso_usuario_idx on public.fyd_progresso(usuario_id);
create index if not exists fyd_certificados_codigo_idx on public.fyd_certificados(codigo);

-- Currículo inicial completo (Linux, Windows/PowerShell, Redes, AD DS, Office,
-- Macros, MikroTik/Fortinet no avançado e trilhas complementares).


-- Controle admin, glossário, eventos de segurança e auditoria (3.1).
alter table public.fyd_usuarios add column if not exists status text not null default 'ativo';
alter table public.fyd_usuarios add column if not exists bloqueado_em timestamptz;
alter table public.fyd_usuarios add column if not exists motivo_bloqueio text not null default '';
alter table public.fyd_usuarios add column if not exists sessao_versao int not null default 1;
alter table public.fyd_usuarios add column if not exists removido_em timestamptz;
alter table public.fyd_certificados add column if not exists revogado_em timestamptz;
alter table public.fyd_certificados add column if not exists motivo_revogacao text not null default '';
create table if not exists public.fyd_glossario (
  id uuid primary key, termo text not null,
  definicao text not null default '', ordem int not null default 1,
  ativo boolean not null default true
);
create table if not exists public.fyd_eventos_seguranca (
  id uuid primary key, tipo text not null,
  usuario_id uuid references public.fyd_usuarios(id) on delete set null,
  email text not null default '', ip text not null default '',
  user_agent text not null default '', detalhe text not null default '',
  criado_em timestamptz not null default now()
);
create table if not exists public.fyd_auditoria_admin (
  id uuid primary key,
  admin_id uuid references public.fyd_usuarios(id) on delete set null,
  admin_email text not null default '', acao text not null,
  alvo_tipo text not null default '', alvo_id text not null default '',
  motivo text not null default '', detalhe text not null default '',
  criado_em timestamptz not null default now()
);
alter table public.fyd_glossario enable row level security;
alter table public.fyd_eventos_seguranca enable row level security;
alter table public.fyd_auditoria_admin enable row level security;
create index if not exists fyd_eventos_tipo_data_idx on public.fyd_eventos_seguranca(tipo, criado_em desc);
create index if not exists fyd_eventos_usuario_idx on public.fyd_eventos_seguranca(usuario_id, criado_em desc);
create index if not exists fyd_auditoria_data_idx on public.fyd_auditoria_admin(criado_em desc);

-- FydelisLab 3.1: prova clara, vídeo, Assembly/C/C++, pentest autorizado e progressão merecida.
alter table public.fyd_dificuldades add column if not exists nota_minima numeric not null default 7;
alter table public.fyd_modulos add column if not exists video_url text not null default '';
alter table public.fyd_modulos add column if not exists video_titulo text not null default '';
alter table public.fyd_modulos add column if not exists video_descricao text not null default '';
alter table public.fyd_modulos add column if not exists video_transcricao text not null default '';
alter table public.fyd_modulos add column if not exists obrigatorio boolean not null default true;
alter table public.fyd_exercicios add column if not exists objetivo text not null default '';
alter table public.fyd_exercicios add column if not exists situacao text not null default '';
alter table public.fyd_exercicios add column if not exists passo text not null default '';
alter table public.fyd_exercicios add column if not exists formato_exemplo text not null default '';
alter table public.fyd_exercicios add column if not exists video_url text not null default '';
alter table public.fyd_exercicios add column if not exists video_titulo text not null default '';
alter table public.fyd_exercicios add column if not exists video_descricao text not null default '';
alter table public.fyd_exercicios add column if not exists video_transcricao text not null default '';
alter table public.fyd_exercicios add column if not exists codigo_trecho text not null default '';
alter table public.fyd_exercicios add column if not exists tipo_exercicio text not null default 'terminal';
alter table public.fyd_exercicios add column if not exists linguagem text not null default '';
alter table public.fyd_exercicios add column if not exists obrigatorio boolean not null default true;
create table if not exists public.fyd_liberacoes_nivel (
  id uuid primary key, usuario_id uuid not null references public.fyd_usuarios(id) on delete cascade,
  dificuldade_id uuid not null references public.fyd_dificuldades(id) on delete cascade,
  motivo text not null default '', liberado_por text not null default '',
  criado_em timestamptz not null default now(), unique(usuario_id, dificuldade_id)
);
alter table public.fyd_liberacoes_nivel enable row level security;
