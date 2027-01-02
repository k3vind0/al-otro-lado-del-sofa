# UMBRA: El Umbral del Vacío

Action-roguelike 3D atmosférico en **Godot 4.8 (Forward+)** con modelos 3D estilizados en **Blender 5.3**, códice ilustrado de jeroglíficos y banda sonora/SFX oscuros.

## Características
- **Menú Principal 3D en vivo** con puerta rúnica iluminada por antorchas y ascuas flotantes.
- **Códice del Umbral** (4 páginas ilustradas con trazos tipo jeroglífico sobre pergamino y revelado animado de tinta).
- **El Refugio (Lobby 3D caminable):** elige entre **Nilo**, **Sera** o **Bram** en sus pedestales, mejora atributos permanentes con Fragmentos de Memoria en la forja de **Marek**, prueba tus armas y Definitiva en el maniquí, y cruza el portón rúnico.
- **Capítulo I continuo (6 salas sin costuras):** Entrada → Sala de Antorchas → Galería de Cristales (**Vela** rescatable) → Fragua de **Marek** → Puente del Abismo → Santuario del Vacío (**El Hombre Vacío**, jefe de 3 fases + drop legendario **Revólver del Vacío** + Portal al Capítulo II).
- **Bucle Roguelike real:** 3 Vida + 3 Escudo con regeneración, dodge-roll con i-frames, 7 armas 3D con cofres aleatorios y mejora por estrellas (★/★★/★★★), 3 Definitivas estilo Valorant, muerte permanente con persistencia de Fragmentos, y transferencia intacta hacia el Capítulo II.

## Controles
- **Moverse:** `WASD` / Flechas / Stick Izquierdo
- **Apuntar / Disparar:** Ratón + Click Izquierdo / Stick Derecho + `RT`
- **Esquivar (i-frames):** `Espacio` / Botón `A`
- **Habilidad Definitiva (100%):** `E` / Click Derecho / `RB`
- **Interactuar (Cofres, NPCs, Pedestales, Portal):** `F` / Botón `X`
- **Cambiar arma:** `Q` / Rueda del Ratón / `1` / `2` / `LB`
- **Pausa / Saltar Códice:** `Esc` / `Start`

## Verificación automática
```powershell
& "C:\Tools\Godot\Godot_v4.8-stable_win64_console.exe" --headless --path . --import
& "C:\Tools\Godot\Godot_v4.8-stable_win64_console.exe" --headless --path . --script res://tests/run_tests.gd
```
