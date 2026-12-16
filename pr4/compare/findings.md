# Порівняння конфігурацій (ПР4)

| Конфігурація | Всього | Валідних за схемою | Помилок | Токенів |
|---|---|---|---|---|
| fuzzy | 14 | 0 | 14 | 1133 |
| structured | 14 | 14 | 5 | 9022 |
| context_eng | 14 | 0 | 14 | 3854 |

## Класифікація помилок
- **syntax** — відповідь не є валідним JSON за схемою.
- **semantic:order_number** — модель вказала номер, якого клієнт не називав.
- **behavioral:both_flags** — одночасно needs_clarification і escalate_to_operator.

Деталі — у `compare/results.json`.