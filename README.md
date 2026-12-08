# Tools для Home Assistant

Інтеграція [Tools](https://github.com/Bobojka/tools) — мікросторінок-хелперів (спільні списки, опитування, матриці).

- **Кожен спільний список — сутність `todo`**: додавай, позначай, змінюй і видаляй пункти з HA (картка To-do, голос, автоматизації) — зміни одразу в Tools; зміни з Tools приходять у HA живими подіями (SSE). Голоси й «беру» — в атрибутах сутності.
- **Дія `bobojka_tools.import_todo`** — перенести наявний todo-список HA (напр. «новий рік меню») у новий спільний список Tools.
- **Дія `bobojka_tools.create_page`** — створити сторінку (список, опитування, матриця), повертає url.
- **Дія `bobojka_tools.create_share_link`** — посилання-ключ для гостей без акаунта (повертає url — можна відправити через Smart Notify).
- **Подія `bobojka_tools_page_changed`** `{slug}` — на кожну зміну сторінки, для автоматизацій.

## Встановлення

HACS → Custom repositories → `https://github.com/Bobojka/tools_ha` (Integration) → встановити → перезапустити HA →
Налаштування → Пристрої та служби → Додати → **Tools**: адреса (`https://tools.bobojkuku.uno`) і токен
(у Tools: Акаунт → Токени API). Дії з HA йдуть від імені власника токена; кожен може підключити свій.

## Приклад: перенести список і поділитися

```yaml
action: bobojka_tools.import_todo
data:
  source: todo.novyi_rik_menu
  title: НР меню 2027
response_variable: imported
---
action: bobojka_tools.create_share_link
data:
  slug: "{{ imported.slug }}"
  role: contributor
  days: 30
response_variable: link
```
