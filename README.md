# cicada web

La portada (`index.html`) y el manual (`manual/`).

La portada (`index.html`) está tejida: fondo de punto jersey, un marco de
punto menta con su cordón, y una cigarra de lana verde con alas de punto
amarillo, recién salida de su muda, sobre un estallido de fieltro rosa
(*keep it under*: la cáscara se queda abajo). La cigarra respira y su ojo
de botón sigue al cursor; con movimiento reducido todo queda quieto.

Las imágenes de `lana/` no se dibujan a mano: las fabrica `lana.py` a partir
de las formas de la cigarra, simulando el material (hebras torcidas que
siguen el volumen, cordón trenzado, fieltro con puntadas, punto jersey,
bordado a punto de satén). Si cambias una forma o un color:

```
python lana.py
```

Necesita numpy, Pillow y OpenCV (`pip install numpy pillow opencv-python`).
El manual usa `lana/entera.webp` y `lana/borde.webp`.

El manual se genera desde los textos del repo de CICADA, para que nunca se
quede atrás. Cuando cambian las guías o el lenguaje:

```
python build.py
```

Lee `../cicada/docs` (o la ruta que le pases) y reescribe las páginas de
`manual/`. El estilo está en `manual/estilo.css` y el coloreado del código en
`manual/manual.js`; esos dos no se generan.
