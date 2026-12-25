# San Diego Pictionary Battle

Picks three random titles to draw, act out or watch. Made for phones.

Open it: https://nafeeal2.github.io/movie-picker/

- Choose from Hollywood, Bollywood and Bangla movies and English TV series
- Limit the years, from 2000 onwards
- Choose how many words the title has
- Switch on lesser-known titles for a tougher game, with or without the year range
- Titles don't repeat until you have nearly run out

## Updating the title list

Needs only Python. Wikipedia limits how fast it can be read, so a full run can take over an hour. If it stops, run it again and it carries on.

```
mkdir work
python tools/fetch_titles.py work
python tools/build_list.py work
```

Titles come from the category pages of [English Wikipedia](https://en.wikipedia.org/), ranked by page views.
