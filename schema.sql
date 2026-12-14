-- testoNews: rode no Supabase (projeto do app Minhas Tarefas): SQL Editor > New query > Run.
-- Guarda os aparelhos que querem receber o aviso do episódio do dia (Web Push).

create table if not exists public.inscricoes_push (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null default auth.uid() references auth.users(id) on delete cascade,
  endpoint text not null unique,
  chaves jsonb not null,
  criada_em timestamptz not null default now()
);

alter table public.inscricoes_push enable row level security;

-- O cadastro do Supabase é livre (o app Tarefas usa o mesmo projeto): só a conta GitHub do dono
-- pode ler e gravar aqui. NÃO remover esta trava.
create or replace function public.testonews_dono() returns boolean
language sql stable as $$
  select lower(coalesce(auth.jwt() -> 'user_metadata' ->> 'user_name', '')) = 'aldenorneto';
$$;

create policy "testonews ver" on public.inscricoes_push
  for select to authenticated using (user_id = (select auth.uid()) and public.testonews_dono());
create policy "testonews criar" on public.inscricoes_push
  for insert to authenticated with check (user_id = (select auth.uid()) and public.testonews_dono());
create policy "testonews apagar" on public.inscricoes_push
  for delete to authenticated using (user_id = (select auth.uid()) and public.testonews_dono());
