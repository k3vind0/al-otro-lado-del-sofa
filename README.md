# UMBRA: El Umbral del Vacío

Action-roguelike 3D atmosférico en **Godot 4.8 (Forward+)** con modelos 3D PBR estilizados en **Blender 5.3**, códice de jeroglíficos de 5 páginas, mazmorras procedurales (`1-1` a `1-5`), 8 *Pactos del Eco*, 9 armas y 40 pistas de audio.

## Novedades v3
- **Salto parabólico real (`Espacio`) y Esquive táctico (`Shift`):** salta ondas de choque y sube a plataformas de ruina sin atravesar jamás el suelo.
- **Rejas físicas (`prop_portcullis.glb`):** al entrar a combate se cierran físicamente TODAS las puertas, incluida la trasera, hasta limpiar la sala.
- **Subcapítulos procedurales `1-1` → `1-5`:** cada piso se genera aleatoriamente con salas de combate, Tesoro, NPCs y Portal; minimapa en tiempo real arriba a la derecha.
- **8 *Pactos del Eco* (Reliquias):** elige 1 de 3 cartas ilustradas al avanzar entre pisos (`1-1→1-2→1-3→1-4→1-5`).
- **9 Armas 3D, 5 Mobs (+ Élites) y 5 NPCs:** *Marek*, *Vela*, *Oráculo de Ceniza*, *Taro el Mercader Errante* y *Estatua Antigua*.
- **Peligros interactivos 3D:** barriles de brasa explosivos en cadena, cajas rompibles y resonadores de cristal con arcos eléctricos.
- **Definitivas corregidas:** *Sobrecarga Solar* de Nilo ralentiza solo a enemigos y balas (jamás `Engine.time_scale`).

## Controles
- **Moverse:** `WASD` / Flechas / Stick Izquierdo
- **Apuntar / Disparar:** Ratón + Click Izquierdo / Stick Derecho + `RT`
- **Saltar:** `Espacio` / Botón Sur (`A`)
- **Esquivar (i-frames):** `Shift` / Botón Este (`B`)
- **Habilidad Definitiva (100%):** `E` / Click Derecho / `RB`
- **Interactuar (Cofres, NPCs, Pedestales, Portal):** `F` / Botón `X`
- **Cambiar arma:** `Q` / Rueda del Ratón / `1` / `2` / `LB`
- **Pausa / Saltar Códice:** `Esc` / `Start`

## Verificación automática
```powershell
& "C:\Tools\Godot\Godot_v4.8-stable_win64_console.exe" --headless --path . --import
& "C:\Tools\Godot\Godot_v4.8-stable_win64_console.exe" --headless --path . --script res://tests/run_tests.gd
```
