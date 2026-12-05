# Log Pose — adiviná el personaje de One Piece

Juego personal estilo "-dle": elegís personajes y comparás sus datos con los del personaje secreto.

## Cómo jugar

Desde esta carpeta:

```
python -m http.server 8000
```

y abrí http://localhost:8000 en el navegador. (Hace falta el servidor: abriendo `index.html` con doble clic
el navegador no deja leer `data/game_characters.json`.)

## Archivos

- `index.html`, `game/style.css`, `game/app.js`: la página del juego.
- `data/game_characters.json`: personajes con sus pistas (lo genera `scripts/build_game_data.py`).
- `scripts/fetch_characters.py`: baja la lista completa de personajes y si salen en el anime.
- `scripts/rank_characters.py`: ordena a los personajes por cuánto aparecen y les asigna la dificultad
  (Grumete, Pirata, Supernova, Yonkou). Los ajustes a mano están en `OVERRIDES`, al principio del archivo.
- `tools/galeria.html`: galería para revisar todos los personajes, fotos, pistas y dificultad.

Para actualizar los datos (por ejemplo, cuando salen capítulos nuevos):

```
python scripts/fetch_characters.py
python scripts/build_game_data.py
```

Datos e imágenes: One Piece Wiki (onepiece.fandom.com). Las fotos no se descargan: las carga el navegador
directo de la wiki, así que hace falta internet.
