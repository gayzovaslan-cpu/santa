# Объединение публичных программ Santa 2026

Файл submission.csv собран из публичных программ. Это отдельный эксперимент,
исходное решение в корне репозитория не менялось. Результат локального
воспроизведения 1 000 задач составляет **123 854 инструкции**.

## Источники и изменения

- 999 программ сохранены из [ozertuu, Santa 2026 SOTA Portfolio Programs, v252](https://www.kaggle.com/datasets/ozertuu/santa-2026-sota-portfolio-programs/versions/252).
  Лицензия Apache 2.0 приложена. Оригинальный credits.json перечисляет авторов
  и источники этой версии.
- Программа scored_0117 заменена на 177 инструкций вместо 181 из
  [Alex Chilton, Rudolph Programs, v959](https://www.kaggle.com/datasets/alexchilton/santa-2026-rudolph-programs/versions/959)
  с заявленной лицензией CC0. Формат JSON унифицирован. Источник каждой
  строки указан в sources.csv.

Для каждой задачи оставлен кратчайший вариант среди проверенных входных
программ. При равной длине приоритет у первого файла. Проверены 16 таблиц
по 1 000 программ и 10 082 дополнительных варианта из
[Lineage Bank v9](https://www.kaggle.com/datasets/xaxipirulazo/santa-2026-frontier-lineage-bank/versions/9).
Дополнительно сверены длины с goodpjw2008 v1157. Поиск по объединённым
графам не дал дополнительных допустимых сокращений. Глобальный минимум
не доказан. Результат совпадает по длине с Rudolph v959 и ozertuu v253.

## Воспроизведение

Для получения того же файла достаточно двух указанных выше версий.
Извлеките best_programs.csv и rudolph_programs.csv под именами
ozertuu-v252.csv и alexchilton-v959.csv соответственно. Из корня проекта
выполните команды с путями к данным.

```bash
python merge_public.py puzzles.csv /tmp/merged ozertuu-v252.csv alexchilton-v959.csv
python santa.py puzzles.csv --verify --output /tmp/merged/submission.csv
cmp public_mix/submission.csv /tmp/merged/submission.csv
```

SHA-256 файла submission.csv равен
`02c4634a81191a6edda172d54873fc022088fd7a7535c75fd07f1a39528b3330`.

Файл не отправлялся на Kaggle. [Правила соревнования](https://www.kaggle.com/competitions/santa-2026/rules)
содержат требование оригинальности. Локальная проверка подтверждает
только корректность и длину арифметических программ.
