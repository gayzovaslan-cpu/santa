# Объединение программ Santa 2026

Локальная проверка всех 1 000 программ дала 123 796 действий. Сокращено
57 действий в 37 задачах по сравнению с public_v960. В каждой задаче длина
совпадает с [Rudolph v992 Алекса Чилтона](https://www.kaggle.com/datasets/alexchilton/santa-2026-rudolph-programs/versions/992).

В sources.csv указано происхождение выбранных строк. При одинаковой длине
сначала сохранялась собственная программа из pair_result.csv (16 строк),
далее previous.csv из [public_v960](../public_v960/README.md) (947 строк).
См. [атрибуцию](../public_mix/credits.json) и [лицензию](../public_mix/LICENSE-APACHE-2.0.txt).
Остальные 37 строк взяты из Rudolph v992 (CC0).

Чтобы воспроизвести результат, сохраните файл rudolph_programs.csv из v992
под именем rudolph-v992.csv и выполните из корня проекта следующие команды.

```bash
cp public_v960/submission.csv previous.csv
python merge_public.py puzzles.csv /tmp/merged992 pair_result.csv previous.csv rudolph-v992.csv
cmp public_v992/submission.csv /tmp/merged992/submission.csv
```

Остальные проверенные источники не сократили ни одной строки.
Файл содержит публичные программы. Учитывайте требование оригинальности
в [правилах соревнования](https://www.kaggle.com/competitions/santa-2026/rules).
