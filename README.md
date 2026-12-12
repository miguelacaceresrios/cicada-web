# cicada web

![cicada](lana/banner.jpg)

En línea: https://miguelacaceresrios.github.io/cicada-web/

La web de CICADA: la portada (`index.html`) y el manual (`manual/`). Son
páginas estáticas, sin dependencias ni paso de compilación: se sirven tal cual.

## La portada

Un póster tejido. A un lado, el nombre, *cicada*, bordado en rojo con cordón
de oro; debajo, el lema, *keep it under*, y los enlaces (descargar, manual,
código) como parches de fieltro. Al otro, la escena, cosida en un panel: la
muda de ámbar agarrada a una rama envuelta en lana, abierta por la espalda, y
la cigarra recién salida colgando de ella. Alrededor, hojas bordadas en
espiga, bayas de pompón, un sol de fieltro y nubes de algodón. El fondo es
fieltro turquesa liso.

La cigarra se mece y su ojo de botón sigue al cursor; con movimiento reducido
todo queda quieto.

## Las imágenes: `lana.py`

Las imágenes de `lana/` no se dibujan a mano: las fabrica `lana.py` a partir
de formas, simulando el material (hebras torcidas que siguen el volumen de la
pieza o el largo de la rama, brillo de cáscara, cordón trenzado, fieltro con
puntadas, punto jersey, bordado a punto de satén). Si cambias una forma o un
color:

```
python lana.py                  # todo (alrededor de un minuto)
python lana.py escena titulo    # o solo algunas: escena, fondo, titulo, banner, icono
```

Necesita numpy, Pillow y OpenCV:

```
pip install numpy pillow opencv-python
```

| Imagen | Qué es |
| --- | --- |
| `escena.webp` | El panel con la rama, la muda, las hojas, el sol y las nubes |
| `cigarra.webp` | La cigarra, aparte para que se pueda mecer |
| `pupila.webp` | El botón del ojo, aparte para que siga al cursor |
| `titulo.webp`, `lema.webp` | *cicada* y *keep it under*, bordados |
| `fondo.webp` | El fieltro del fondo, que se repite sin costura |
| `entera.webp` | Todo junto y más pequeño, para la portada del manual |
| `banner.jpg` | El banner para compartir (1200 × 630): el ornamento de jojloma y el título |
| `favicon.*`, `apple-touch-icon.png` | El ícono: un botón de fieltro con una *c* bordada (en la raíz) |

`404.html` es la página de lo que no existe: la escena sin la cigarra. Usa
rutas que empiezan por `/cicada-web/`; si la web pasa a un dominio propio,
hay que cambiarlas.

Los títulos se bordan con Georgia (`C:/Windows/Fonts/georgiaz.ttf`); en otro
sistema, `lana.py` usa la fuente por defecto de Pillow.

## El manual

Se genera desde los textos del repo de CICADA, para que nunca se quede atrás.
Cuando cambian las guías o el lenguaje:

```
python build.py                     # lee ../cicada/docs
python build.py C:/ruta/a/cicada    # o el repo que digas
```

Reescribe las páginas de `manual/` y copia las capturas de las guías. El
estilo está en `manual/estilo.css` y el coloreado del código en
`manual/manual.js`; esos dos no se generan.
