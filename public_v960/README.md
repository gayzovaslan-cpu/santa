# Сравнение с Rudolph v960

Основа — [public_mix](../public_mix/README.md), её [атрибуция](../public_mix/credits.json)
и [лицензия](../public_mix/LICENSE-APACHE-2.0.txt) сохраняются.
Единственное изменение — scored_0618 из [Rudolph v960](https://www.kaggle.com/datasets/alexchilton/santa-2026-rudolph-programs/versions/960)
Алекса Чилтона (CC0), 96 действий вместо 97. В sources.csv имя submission.csv
обозначает исходный public_mix/submission.csv.

Сохраните rudolph_programs.csv из архива под именем rudolph-v960.csv.
SHA-256 входного файла равен 22f2eaf735104d36dcc6fc6e0bb0b486c9bacdc04d334aeed3ac1d34f3734381.

```bash
python merge_public.py puzzles.csv /tmp/updated public_mix/submission.csv rudolph-v960.csv
python santa.py puzzles.csv --verify --output /tmp/updated/submission.csv
```

Локально проверено 123 853 действия. Поиск общего числа для двух ветвей
проверил 26 357 кандидатов. Перестановка операций для устранения повтора
в scored_0051 с шириной 512 и 4096 также не дала экономии.
Это публичный эксперимент. Учитывайте требование оригинальности в
[правилах соревнования](https://www.kaggle.com/competitions/santa-2026/rules).
