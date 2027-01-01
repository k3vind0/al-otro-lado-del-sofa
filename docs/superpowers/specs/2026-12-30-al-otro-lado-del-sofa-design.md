# Al otro lado del Sofá — Documento de Diseño

**Fecha:** 2026-12-30
**Estado:** Aprobado por el usuario (2026-12-30)
**Repositorio:** `https://github.com/k3vind0/al-otro-lado-del-sofa` (público, rama `main`)

---

## 1. Intención y el «por qué»

Construir un juego indie original desde cero que sea **bonito, entretenido y con alma**, sin ser una copia ni un shooter de mazmorras estilo *Soul Knight*.

De *Soul Knight* se conservan los pilares emocionales que enganchan: **estética con personalidad, historia con misterio, jefes memorables, elenco variado de personajes y multijugador cooperativo**.

El corazón emocional del juego es **«volver a ser niño por última vez»**: la mezcla entre las tardes despreocupadas de juegos con amigos y ese contraste nocturno raro y nostálgico de cuando uno era pequeño y los objetos cotidianos en la penumbra parecían gigantes o misteriosos.

### Tono y referencia atmosférica (inspiración *Little Nightmares* suavizada)
- **Decidido por el usuario:** contraste suave y sanador entre **luz cálida** (lámpara de escritorio, sol de tarde, cobijas) y **sombra nocturna** (azul-índigo suave, muebles enormes que hacen sentir pequeños a los personajes, ecos de una tarde/noche de lluvia), tomando la **escala y atmósfera visual de *Little Nightmares*** pero traducida a un **cuento tierno y artesanal**, nunca terror crudo, sangre ni angustia constante.
- **Presencia nocturna tratada con ternura:** la silueta vacía recordada de la noche aparece de forma sutil y melancólica como **El Abrigo Vacío** (una silueta de percha y tela oscura en el borde de la penumbra). No es un monstruo sádico: se alimenta del olvido, y cuando los jugadores encienden la lámpara y juegan juntos se descubre qué era en realidad (un abrigo viejo colgado en la silla) y se transforma en un cierre sereno y luminoso.

---

## 2. Objetivos, no-objetivos y anti-objetivos

### Objetivos
- Entregar una experiencia **bonita a primera vista** en formato **2.5D diorama artesanal** (maquetas 3D sencillas de cartón, tela, pinzas y madera + personajes 2D recorte de papel tipo *stop-motion*).
- Ofrecer una mecánica central distinta y memorable (**«Dobla, Pega y Golpea»** con **luz que calma/debilita** y **salto corto**), divertida tanto en solitario (1P sin bloqueos) como en cooperativo (2–4P).
- Soportar **multijugador en PC desde el primer prototipo jugable**: 2 jugadores en **un mismo teclado** + soporte de mandos hasta **4 jugadores**, y compatibilidad natural con *Steam Remote Play Together* / *Parsec*.
- Diseñar controles simples (mover + **salto corto** + **3 acciones**) y desacoplados para poder escalar después a **online por código** y evaluar un futuro port móvil sin reescribir la lógica.
- Arrancar con un **prototipo vertical pequeño (v0)** que ya pase por el pipeline real **Blender 5.3 → Godot 4.8** para validar estética y diversión desde el inicio.

### No-objetivos (fuera de alcance en v1)
- No construir servidores dedicados, *matchmaking* global, cuentas de usuario ni anti-trampa en la primera versión.
- No construir un port móvil funcional desde el primer día (solo cuidar simplicidad de controles y diseño adaptable).
- No escribir cinemáticas largas ni muros de texto.
- No modelar activos hiperrealistas ni animaciones esqueléticas 3D complejas para cada objeto.

### Anti-objetivos (qué sería un fracaso aunque funcione técnicamente)
- Que termine pareciendo un **clon de *Soul Knight*** con otra *skin* (armas de fuego, salas oscuras genéricas, botón repetido).
- Que el tono se vuelva **deprimente, terrorífico o estresante** en vez de nostálgico, acogedor y sanador.
- Quedarse atascado en *netcode hell* o en un scope 3D gigante sin tener una sola habitación divertida jugable.
- Usar IA para generar assets finales sueltos e incoherentes (la IA apoya bocetos, paletas e ideas; el arte final sigue una paleta y silueta coherentes).

---

## 3. Restricciones y entorno actual

- **Equipo del usuario (verificado):** Windows, **Blender 5.3** instalado (con plugin MCP de Blender disponible), **Unity Hub / Unity `6000.7.0f1`**, `git` 2.52, `gh` 2.105 (autenticado en `k3vind0`), Node.js, Python y `winget`.
- **Godot 4.8 (Standard / GDScript):** ya descargado en `C:\Tools\Godot\Godot_v4.8-stable_win64.exe` (consola: `C:\Tools\Godot\Godot_v4.8-stable_win64_console.exe`).
- **Skills de GitHub:** guardar en el proyecto (`.agents/skills/`) solo las skills con más estrellas y licencias seguras que realmente encajen con Godot 4.8 + Blender 5.3 (ver sección 7).
- **Licencias:** priorizar `MIT` / `Apache-2.0` para evitar problemas si algún día el proyecto se publica comercialmente.
- **Idioma del proyecto:** interfaz y narrativa inicialmente en español (textos externalizados en recursos/tablas simples para traducción futura).

---

## 4. Enfoques técnicos considerados (Approaches)

| Enfoque | Qué ofrece | Qué sacrifica | Decisión |
| :--- | :--- | :--- | :--- |
| **A. Godot 4.8 (3D ligero + `Sprite3D`) + Blender 5.3** | Muy ligero para iterar un diorama 2.5D; escenas en texto plano fáciles de editar y revisar en Git; GDScript sencillo; soporte nativo de múltiples dispositivos de entrada (`Device ID` / acciones por jugador); exporta a PC/móvil/web; sinergia limpia con skills MIT/Apache-2.0 (`awesome-gamedev-agent-skills`, `EL4CTEO/blender-skills`, `godogen`). | Requiere descargar Godot (~100 MB portable) y tiene menos plugins comerciales 3D que Unity. | **Elegido** *(decisión del proyecto)* |
| **B. Unity 6 (`6000.7.0f1`, ya instalado) + Blender 5.3** | Cero descargas de motor; ecosistema maduro para shaders, iluminación y publicación multiplataforma; plugin oficial de Unity y `Unity-Technologies/skills` (*Unity Companion License*). | Editor y compilaciones más pesadas; mayor curva inicial y escenas menos cómodas de iterar en texto plano desde cero. | Descartado por ahora |
| **C. Web 2.5D (Three.js + TypeScript) + Blender 5.3** | Arranca rápido en navegador y se comparte por enlace; existen kits pequeños como `fournarin/claymation` y `sloemo01/diorama`. | Físicas 2.5D de solapas, audio espacial y mandos locales más manuales; online web exige servidor de señalización WebRTC. | Descartado por ahora |

---

## 5. Diseño del juego

### 5.1 Estética, cámara y geometría (2.5D diorama artesanal)
- **Habitaciones tipo «caja de zapatos» frontal abierta:** *(nuestra decisión técnica)* cada habitación es una maqueta 3D modelada en **Blender 5.3** con 3 paredes + suelo + muebles gigantes biselados (libros apilados como plataformas/escaleras, cajas, pinzas, botones, lámpara de escritorio enorme), sin cámara libre 360°. El futuro «giro de página» de *El Borrón* se hará alternando entre dos caras prearmadas (A ↔ B).
- **Contraste cálido ↔ nocturno:**
  - **Zonas de luz cálida:** miel, terracota, crema papel, ocre solar y amarillo lámpara.
  - **Zonas de penumbra:** azul-índigo suave, lavanda grisáceo y sombras suaves (nunca negro puro).
- **Personajes y enemigos (`Sprite3D`):** recortes 2D planos con **borde blanco tipo pegatina**, ligera textura de grano de papel y animación *stop-motion* intencionada (4–6 cuadros + *squash & stretch* por código). Usar `Sprite3D` evita mezclar `Skeleton2D` dentro de 3D.
- **Cámara:** perspectiva fija elevada tipo maqueta (*tilt-shift* suave), con zoom/desplazamiento elástico leve para mantener siempre en pantalla a todos los jugadores activos.

### 5.2 Loop principal: «Luz, Dobla, Pega y Calma»
- **Luz que calma y debilita (decidido por el usuario):** en la penumbra las travesuras son rápidas/duras (protegidas por su sombra); cuando entran en una zona iluminada (lámpara encendida, tapa abierta o pegatina *Sol de Purpurina*), **se aturden o se vuelven blandas** y los jugadores las **«desabrochan» / calman** con golpes artesanales o atrapándolas con solapas. **Victoria de sala:** encender las lámparas clave y calmar a todas las travesuras de la habitación (sin violencia gráfica ni barras agresivas de shooter).
- **Movimiento y verticalidad (decidido por el usuario):** caminata 3D en `CharacterBody3D` + **salto corto** (4.ª tecla dedicada) para subir libros apilados, cruzar huecos y sentirse de plataformas estilo *Little Nightmares* amable. *(Nuestra decisión)*: caer fuera de la mesa/plataforma cuesta 1 doblez y devuelve al jugador al último borde seguro; nunca hay muerte instantánea injusta.
- **Acoplamiento de luz en gameplay *(nuestra decisión)*:** la detección de luz/sombra usa **zonas analíticas desacopladas (`Area3D`)** sincronizadas con lámparas, tapas y pegatinas *Sol de Purpurina* (deterministas, baratas y listas para sincronizar online luego), mientras las sombras 3D reales se usan para la belleza visual.
- **Solapas de cartón (*foldables*) *(nuestra decisión)*:** estado alternable fijo (**abierta ↔ cerrada**) que actúa como puente, rampa, tapa de luz o trampa. Al cerrarse, cualquier enemigo dentro recibe aturdimiento y es empujado a espacio seguro; los jugadores siempre son empujados al borde seguro (cero *softlocks*).
- **Energía y derrota *(nuestra decisión)*:** cada personaje tiene **dobleces de papel** (energía/vida). Al quedarse sin dobleces se **pliega en un avioncito de papel** (invulnerable mientras pide ayuda). Si *todos* los jugadores quedan plegados, la habitación se reinicia desde la última lámpara encendida.

### 5.3 Controles, targeting y multijugador
**Esquema unificado (mover + salto corto + 3 acciones + emote opcional):**

| Acción | Jugador 1 (teclado) | Jugador 2 (teclado) | Mandos (P1–P4) |
| :--- | :--- | :--- | :--- |
| Mover | `W A S D` | `Flechas` | Stick izquierdo / D-pad |
| **Salto corto** | `Espacio` | `Shift Derecho` | Botón Sur (A / ✕) |
| **Acción 1 — Golpe / Interactuar** | `F` | `J` | Botón Oeste (X / □) |
| **Acción 2 — Doblar / Pegar pegatina** | `G` | `K` | Botón Norte (Y / △) |
| **Acción 3 — Habilidad del personaje** | `E` | `L` | Botón Este (B / ○) |
| Emote / Chocar manos *(opcional)* | `Q` | `I` | L1 / R1 |

**Reglas claras de contexto y pegatinas *(nuestra decisión)*:**
- **Prioridad en Acción 1:** si estás junto a un interruptor de lámpara o un amigo plegado, interactúa/desdobla; si no, ejecuta golpe artesanal rápido hacia donde miras. *(Revivir también funciona permaneciendo junto al avioncito un instante.)*
- **Prioridad en Acción 2:** si estás junto a una solapa interactuable (mostrando un icono flotante), la **dobla**; si no, **estampa la pegatina activa en el suelo** delante del personaje (auto-apuntado según dirección de mirada; pegar en paredes o entidades móviles se pospone para v1).
- **Economía de pegatinas:** recargables por *cooldown* (evita bloqueos si alguien gasta una pegatina fuera de lugar), con un límite máximo de pegatinas activas por sala (al poner otra nueva, la más antigua se despega con animación suave).

**Multijugador y solitario (1P):**
- **Solitario (decidido por el usuario):** todas las habitaciones y puzzles son **completables por 1 jugador sin bloqueos** (no se exigen dos interruptores simultáneos). Más adelante puede sumarse una mascota/ayudante sencillo opcional.
- **v0–v1 (PC local):** 1P o 2P en el mismo teclado (`Shift Derecho` evita depender de teclado numérico en laptops), hasta 4P combinando teclado + mandos, más *Steam Remote Play Together* / *Parsec* para jugar a distancia gratis.
- **v2 (online futuro / posible móvil):** en v0 se implementa desacoplamiento ligero **`PlayerInputSource → comandos abstractos`** (sin boilerplate prematuro de *rollback*/red ni `RigidBody3D` para gameplay), facilitando conectar luego salas por código (`ENet` → `GodotSteam` / `EOS`).

### 5.4 Historia, hub y estructura narrativa
- **Premisa:** en una tarde de lluvia que se vuelve noche, una gota de tinta despierta el cuaderno de dibujos olvidado bajo la cama y arrastra a los protagonistas al **Reino de la Manta**, donde las sombras borran los colores y recuerdos de la infancia.
- **Hub evolutivo — El Escritorio-Mapa:** un libro abierto bajo la lámpara. Cada Sello de Color recuperado enciende farolitos, recupera dibujos y trae amigos al hub.
- **Álbum de Postales:** sin muros de texto; cada zona/jefe desbloquea 1 ilustración + **2 líneas tiernas o divertidas** que revelan el misterio de *El Abrigo Vacío*.
- **Arco final:** los enemigos borran los dibujos por miedo a que el dueño del cuarto, al crecer, los tire. **El Abrigo Vacío** encarna el olvido y el miedo nocturno; al encender todas las lámparas y jugar juntos se revela su forma real (una prenda en la silla) y el juego cierra celebrando *haber vuelto a ser niño por última vez*.

### 5.5 Habitaciones, elenco y jefes (visión v1 completa)
- **Zonas (4 + hub):** *Escritorio-Mapa* (hub), *Mesita de Noche*, *Pasillo de Calcetines*, *Fuerte de Cojines* y *La Silla junto a la Ventana* (encuentro final).
- **Personajes jugables (4):**
  - **Pinta** *(Pincel Valiente)* — **Trazado Vivo:** línea de acuarela que frena travesuras o acelera aliados.
  - **Clip** *(Explorador de Aluminio)* — **Enganche:** tirón corto a distancia sobre solapas, bloques o aliados.
  - **Borrador** *(Caballero Goma)* — **Borrado Rápido:** rueda borrando charcos de tinta, proyectiles y escudos manchados.
  - **Lupa** *(Búho de Celofán)* — **Haz de Lámpara:** ilumina penumbra, revela solapas ocultas y recarga pegatinas.
- **Jefes memorables (4):**
  1. **El Rey Pinza** — usar solapas doblables para hacerle pinza y desabrocharlo.
  2. **La Araña-Grapadora** — despegar sus *post-its* tímidos y estampar una pegatina gigante en su punto débil.
  3. **El Borrón** — alterna cara A ↔ cara B del diorama para esquivar y pintarlo entre todos.
  4. **El Abrigo Vacío** *(encuentro final poético)* — no se vence golpeándolo con furia; se coordinan solapas, pegatinas de luz y habilidades para encender las lámparas del cuarto hasta revelar su forma pacífica.

---

## 6. Alcance exacto del Prototipo v0 (Vertical Slice mínimo)

**Objetivo único de v0:** validar en una sola sala que el **pipeline Blender 5.3 → Godot 4.8** luce bonito y que **saltar, encender luz, doblar solapa, estampar *Sol de Purpurina*, calmar pinzas y jugar 2P en el mismo teclado** se siente genuinamente divertido.

**Contenido exacto de v0:**
- **1 habitación-caja real exportada desde Blender 5.3 (`.glb`)** (*Mesita de Noche — prueba*), con 1 desnivel de libros apilados para el salto corto, 1 foco de lámpara cálida y 1 rincón de sombra azul-índigo.
- **2 personajes jugables en el mismo teclado** (recortes provisionales limpios con borde blanco): **Pinta** (con *Trazado Vivo* simple) y **Clip** (con *Enganche* simple hacia la solapa/amigo).
- **1 solapa doblable** (abierta ↔ cerrada: sirve de puente o pestaña de aturdimiento) + **1 pegatina** (**`Sol de Purpurina`** recargable por *cooldown*, solo en suelo).
- **1 tipo de enemigo simple** (travesura de pinza de madera: en sombra es rápida y dura; bajo la luz o *Sol de Purpurina* se aturde y se puede desabrochar/calmar).
- **1 interruptor de lámpara** + **revivir como avioncito de papel** + **condición de victoria simple** (lámpara encendida + pinzas calmadas → cartelito tierno de sala despejada / reintentar).
- **Completable en 1P** (sin requerir pulsar cosas a la vez) y **disfrutable en 2P en el mismo teclado**.
- **Fuera de v0:** *Estrella de Rebote*, *Borrador*, *Lupa*, los 4 jefes, hub completo, menú complejo, guardado persistente y online.

---

## 7. Plan de skills en GitHub (`.agents/skills/`)

Una vez aprobado este diseño (e instalado Godot 4.8), se copiarán al repo —con `THIRD_PARTY_NOTICES.md` indicando URL, commit y licencia, y tras revisión manual de cada `SKILL.md` y sus `scripts/`— solo las skills que encajan con Godot 4.8 + Blender 5.3:
- **`gamedev-skills/awesome-gamedev-agent-skills`** (Apache-2.0) — router + skills de Godot 4, diseño de niveles/juegos, IA de enemigos y multijugador.
- **`EL4CTEO/blender-skills`** (MIT) — modelado modular/diorama y QA de exportación `.glb` en Blender 5.x sin APIs pagas ni MCP externo obligatorio.
- *(Opcional tras revisar)* **`htdt/godogen`** (MIT) — solo si aporta mejoras reales sobre `awesome-gamedev-agent-skills`.
- *(Opcional en fase de audio)* **`owoevan-dev/music-skill`** / **`sfx-skill`** (MIT).

---

## 8. Decisiones que quedan para el constructor / implementación

- Estructura exacta de carpetas del proyecto Godot (`scenes/`, `scripts/`, `assets/models/`, `assets/sprites/`, `data/`).
- Velocidades de movimiento, altura/arco del salto corto, tiempos de *wind-up*, knockback, *cooldown* de *Sol de Purpurina* y cantidad de dobleces.
- Implementación exacta del shader/material de cartón mate, borde blanco de pegatina y grano sutil de papel.
- Herramienta final de audio/efectos y paleta de exportación de texturas en Blender 5.3 (*gradient atlas* vs. *vertex colors*).
- Ajustes de teclas en pruebas reales de *ghosting* en teclado de membrana.
- Momento exacto para activar un *swarm* de trabajo paralelo (recomendado recién **después** de validar v0).

---

## 9. Riesgos y mitigaciones

| Riesgo | Mitigación |
| :--- | :--- |
| Colisiones 2.5D confusas al doblar solapas + salto corto | Estados discretos (abierta ↔ cerrada), empuje automático a borde seguro e indicadores visuales claros. |
| Alcance 3D se dispara en Blender | Cajas modulares con una sola paleta cálida/fría y pocos polígonos biselados; sin esculpido. |
| Ghosting al jugar 2P en un teclado | Separar zonas físicas (`WASD+FGE+Espacio` vs. `Flechas+JKL+Shift Der.`), más soporte de mando y reasignación. |
| El contraste nocturno se siente triste o pesado | Mantener siempre un punto focal de luz cálida, colores saturados suaves en los recortes y humor/torpeza en enemigos y postales. |
| Sobre-ingeniería antes de probar diversión | Desacoplar solo `PlayerInputSource → comandos` en v0; congelar historia completa, jefes extra y online hasta validar v0. |
