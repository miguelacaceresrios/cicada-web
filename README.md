<p align="center">
  <img src="lana/banner.jpg" alt="cicada, bordado sobre un fondo tejido con ramitas de jojloma">
</p>

<p align="center">
  <b>keep it under</b><br>
  la web de CICADA, el lenguaje para escribir hardcore, gabber y hakken como texto
</p>

<p align="center">
  <a href="https://miguelacaceresrios.github.io/cicada-web/">portada</a> ·
  <a href="https://miguelacaceresrios.github.io/cicada-web/manual/">manual</a> ·
  <a href="https://github.com/miguelacaceresrios/cicada/releases/latest">descargar</a> ·
  <a href="https://github.com/miguelacaceresrios/cicada">código de cicada</a>
</p>

---

La cigarra pasa años enterrada antes de salir. Esta web es el sitio donde
sale: una portada que la muestra recién salida de su muda y un manual para
quien quiera seguirla.

Todo es HTML y CSS estático. No hay dependencias ni paso de compilación, y
GitHub Pages lo sirve tal cual desde `master`.

```
cicada-web/
├── index.html        la portada
├── 404.html          lo que no existe
├── lana/             las imágenes, todas de lana
├── lana.py           el telar que las fabrica
├── fuentes/          Fredoka y Nunito, con su licencia
├── manual/           el manual, generado
└── build.py          el que genera el manual
```

## La portada

Es un póster tejido. A un lado está la escena, cosida en un panel de punto.
La muda de ámbar sigue agarrada a una rama envuelta en lana, abierta por la
espalda, y la cigarra verde cuelga de ella recién salida. Alrededor hay hojas
bordadas en espiga, bayas de pompón, un sol de fieltro y nubes de algodón.

Al otro lado están *cicada* bordado en rojo con cordón de oro, *keep it under*
debajo, y tres parches de fieltro para descargar, leer el manual o ver el
código.

La cigarra se mece despacio y su ojo de botón te sigue con la mirada. Si
tienes activado el movimiento reducido, se queda quieta.

## `lana.py`, el telar

Nada de `lana/` está dibujado a mano. `lana.py` parte de formas simples y
simula el material encima:

- **Hebras torcidas** que siguen el volumen de cada pieza o el largo de la rama
- **Brillo de cáscara** para la muda
- **Cordón trenzado** para los contornos de oro
- **Fieltro** con puntadas a mano
- **Punto jersey** para los paneles y el fondo del banner
- **Bordado a punto de satén** para las letras

Necesita numpy, Pillow y OpenCV:

```
pip install numpy pillow opencv-python
```

Para tejer todo de nuevo (tarda alrededor de un minuto) o solo algunas piezas:

```
python lana.py
python lana.py escena titulo     # escena, fondo, titulo, banner, icono, app
```

| Pieza | Qué es |
| --- | --- |
| `escena.webp` | El panel con la rama, la muda, las hojas, el sol y las nubes |
| `cigarra.webp` | La cigarra sola, para que pueda mecerse |
| `pupila.webp` | El botón del ojo, que sigue al cursor |
| `titulo.webp` · `lema.webp` | *cicada* y *keep it under*, bordados |
| `fondo.webp` | El fieltro turquesa, que se repite sin costura |
| `banner.jpg` | La imagen para compartir (1200 × 630): ramitas de jojloma y el título |
| `favicon.*` · `apple-touch-icon.png` | Un botón de fieltro rojo con una *c* bordada (en la raíz) |
| `app.png` | El ícono de CICADA Studio (512): la cigarra de frente, tejida, en un botón de punto. Se copia a `cicada/crates/cicada-studio/assets` |
| `banner-repo.jpg` | El banner del README de cicada (1600 × 500), el mismo bordado en apaisado |

Las letras se bordan con Georgia (`C:/Windows/Fonts/georgiaz.ttf`). En otro
sistema, `lana.py` usa la fuente por defecto de Pillow.

## El manual

El manual sale de los textos del repo de CICADA, así nunca se queda atrás.
Cuando cambian las guías o el lenguaje:

```
python build.py                      # lee ../cicada/docs
python build.py C:/ruta/a/cicada     # o el repo que le indiques
```

Esto reescribe las páginas de `manual/` y copia las capturas de las guías.
Hay dos archivos que no se generan y se editan a mano: `manual/estilo.css`
para el estilo y `manual/manual.js` para colorear el código.

## Detalles

- `404.html` muestra la escena sin la cigarra: *aquí solo quedó la muda*. Usa
  rutas que empiezan por `/cicada-web/`, así que si la web pasa a un dominio
  propio hay que cambiarlas.
- Las letras de la web son Fredoka (títulos y botones) y Nunito (texto),
  servidas desde `fuentes/` con su licencia OFL, sin pedir nada a Google.
- La vista previa al compartir (`og:image`) apunta a `lana/banner.jpg` con la
  URL completa de GitHub Pages.

---

<p align="center"><sub>hecho por Miguel Ángel Cáceres Ríos · tejido con <code>lana.py</code></sub></p>
