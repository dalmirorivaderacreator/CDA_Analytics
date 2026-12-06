-- Grain: one row per LLM model seen in the data.
with usage as (
    select
        model,
        min(started_at) as first_seen_at,
        max(started_at) as last_seen_at,
        count(*) as lifetime_calls
    from {{ ref('stg_cda__llm_calls') }}
    group by model
),
provider as (
    select model, max(provider) as provider
    from {{ ref('seed_model_pricing') }}
    where valid_to is null
    group by model
)
select
    {{ surrogate_key(['u.model']) }} as model_key,
    u.model,
    coalesce(p.provider, 'unknown') as provider,
    u.first_seen_at,
    u.last_seen_at,
    cast(u.lifetime_calls as bigint) as lifetime_calls,
    u.last_seen_at >= (select max(last_seen_at) from usage) - interval 14 day as is_active
from usage as u
left join provider as p on u.model = p.model
