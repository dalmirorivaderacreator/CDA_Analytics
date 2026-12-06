{# Deterministic surrogate key: md5 over '|'-joined, NULL-safe string casts. #}
{% macro surrogate_key(columns) -%}
    md5(concat_ws('|', {%- for c in columns %} coalesce(cast({{ c }} as varchar), '_null_'){{ "," if not loop.last }}{% endfor %}))
{%- endmacro %}
