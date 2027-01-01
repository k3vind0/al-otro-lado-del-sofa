# Third-Party Notices — *Al otro lado del Sofá*

Este proyecto incluye copias *vendorizadas* de **36 agent skills** de código abierto dentro de [`.agents/skills/`](./.agents/skills/), seleccionadas específicamente para **Godot 4.8 (GDScript, 2.5D/3D diorama + `Sprite3D`)** y **Blender 5.3**. Ningún archivo `SKILL.md` ni script fue modificado respecto al commit fijado.

Fecha de copia y auditoría de seguridad: **2026-12-30**.

---

## 1. `gamedev-skills/awesome-gamedev-agent-skills`

- **URL:** `https://github.com/gamedev-skills/awesome-gamedev-agent-skills`
- **Commit SHA fijado:** `87a50afff22be42be0deb8f60c85fac1189794e4`
- **Licencia:** Apache License 2.0 (texto completo al final de este archivo y en `https://www.apache.org/licenses/LICENSE-2.0`)
- **Skills copiadas (25):**

| Skill instalada en `.agents/skills/` | Ruta en repo origen |
| :--- | :--- |
| `audio-design` | `skills/disciplines/audio-design` |
| `camera-systems` | `skills/disciplines/camera-systems` |
| `dialogue-systems` | `skills/disciplines/dialogue-systems` |
| `game-ai` | `skills/disciplines/game-ai` |
| `game-feel` | `skills/disciplines/game-feel` |
| `game-ui-ux` | `skills/disciplines/game-ui-ux` |
| `game-visuals` | `skills/disciplines/game-visuals` |
| `godot-3d-essentials` | `skills/godot/godot-3d-essentials` |
| `godot-animation` | `skills/godot/godot-animation` |
| `godot-audio` | `skills/godot/godot-audio` |
| `godot-export` | `skills/godot/godot-export` |
| `godot-gdscript` | `skills/godot/godot-gdscript` |
| `godot-gdscript-headless-testing` | `skills/godot/godot-gdscript-headless-testing` |
| `godot-multiplayer` | `skills/godot/godot-multiplayer` |
| `godot-nodes-scenes` | `skills/godot/godot-nodes-scenes` |
| `godot-physics` | `skills/godot/godot-physics` |
| `godot-resources` | `skills/godot/godot-resources` |
| `godot-shaders` | `skills/godot/godot-shaders` |
| `godot-signals-groups` | `skills/godot/godot-signals-groups` |
| `godot-ui-control` | `skills/godot/godot-ui-control` |
| `input-systems` | `skills/disciplines/input-systems` |
| `level-design` | `skills/disciplines/level-design` |
| `physics-tuning` | `skills/disciplines/physics-tuning` |
| `platformer` | `skills/genres/platformer` |
| `puzzle` | `skills/genres/puzzle` |

*(No se copiaron `router`, skills de Unity, Unreal, Bevy, Roblox, Defold, LÖVE, Pygame, Ebitengine, Phaser, PixiJS, Three.js, `godot-csharp`, `godot-tilemap`, `godot-2d-movement` ni workflows de publicación/jams.)*

### Texto `NOTICE` de origen (verbatim)

```text
awesome-gamedev-agent-skills
Copyright 2026 Abhishek Barali and the awesome-gamedev-agent-skills contributors

This product is licensed under the Apache License, Version 2.0 (see LICENSE).

All skills in this repository are original works. They were authored from primary
documentation (engine and framework docs, language references, and platform
specifications). Third-party sources and other skill collections were studied for
general patterns only; no text or code was copied from them.

Game engine, framework, and platform names referenced in this repository
(including but not limited to Godot, Unity, Unreal Engine, Phaser, PixiJS,
three.js, Babylon.js, Bevy, GameMaker, LÖVE, and MonoGame) are trademarks of
their respective owners and are used for identification and descriptive purposes
only. Their use does not imply any affiliation with or endorsement by those owners.
```

---

## 2. `EL4CTEO/blender-skills`

- **URL:** `https://github.com/EL4CTEO/blender-skills`
- **Commit SHA fijado:** `b41afe28b202d88502666979493aaf093e3fccef`
- **Licencia:** MIT License
- **Skills copiadas (11):**

| Skill instalada en `.agents/skills/` | Ruta en repo origen |
| :--- | :--- |
| `blender-asset-qa` | `skills/blender-asset-qa` |
| `blender-core` | `skills/blender-core` |
| `blender-environment-kits` | `skills/blender-environment-kits` |
| `blender-export-pipelines` | `skills/blender-export-pipelines` |
| `blender-hardsurface-modeling` | `skills/blender-hardsurface-modeling` |
| `blender-lighting-lookdev` | `skills/blender-lighting-lookdev` |
| `blender-pbr-materials` | `skills/blender-pbr-materials` |
| `blender-pipeline-automation` | `skills/blender-pipeline-automation` |
| `blender-retopology-uv` | `skills/blender-retopology-uv` |
| `blender-scene-setup` | `skills/blender-scene-setup` |
| `blender-stylized-npr` | `skills/blender-stylized-npr` |

*(No se copiaron `blender-addon-development`, `blender-animation`, `blender-character-rigging`, `blender-clothing`, `blender-compositing`, `blender-facial-shapekeys`, `blender-game-optimization`, `blender-gaussian-splats`, `blender-geometry-nodes`, `blender-hair-grooming`, `blender-rendering`, `blender-sculpting`, `blender-simulation`, `blender-texture-baking`, `blender-video-editing` ni `blender-weather-fx`.)*

### Nota de rutas locales
Los `SKILL.md` de `EL4CTEO/blender-skills` mencionan internamente rutas tipo `skills/blender-core/scripts/...`; en este repo viven en `.agents/skills/blender-core/scripts/...`. Cada carpeta incluye su propia copia de `_bpyx.py`, por lo que son autocontenidas. Binario local de Blender: `C:\Program Files\Blender Foundation\Blender 5.3\blender.exe`.

### Texto de licencia MIT (`EL4CTEO/blender-skills`)

```text
MIT License

Copyright (c) 2026 EL4CTEO

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

---

## 3. Repositorio evaluado y NO instalado: `htdt/godogen`

- **URL:** `https://github.com/htdt/godogen` (commit revisado: `07eaa1d11e82dc15bfdee1fcda994ec09cb6d965`, MIT)
- **Motivo de exclusión:** Solo contiene 2 skills (`asset-gen` y `engine-guide`). `asset-gen` se enfoca en APIs pagas de generación de imágenes/3D/audio (`OPENAI_API_KEY`, `XAI_API_KEY`, `GEMINI_API_KEY`, `TRIPO_API_KEY`) o en la suite GPU local `godogen_assets`, lo cual choca con la decisión del proyecto de no depender de APIs pagas ni generar assets finales sueltos por IA. `engine-guide` duplica guías de elección/configuración de Godot ya cubiertas por `awesome-gamedev-agent-skills`.

---

## 4. Scripts incluidos y resultado de auditoría de seguridad

Antes de copiar las 36 carpetas se auditó el frontmatter (`name` + `description`) de cada `SKILL.md` y se revisaron todos los archivos en búsqueda de comandos destructivos, descargas ocultas, llamadas de red, telemetría, API keys obligatorias o *prompt injections*.

- **Resultado:** `0` errores de frontmatter, `0` hallazgos maliciosos, `0` dependencias de red/API keys pagas y `0` borrados de archivos.
- **Falsos positivos revisados manualmente:**
  - `dialogue-systems` (`SKILL.md`, `runner.md`): solo advierte *no usar* `eval()` en expresiones de diálogo.
  - `blender-core/scripts/run_in_blender.py`: usa `subprocess` únicamente para ejecutar `blender` (y `wslpath` en WSL).
  - `toon_setup.py`, `smart_material.py`, `qa_check.py`: referencias a `socket` corresponden a sockets de nodos de shader de Blender, no a red.

### Lista completa de scripts incluidos (37 archivos)

**Desde `awesome-gamedev-agent-skills` (6):**
- `godot-3d-essentials/assets/check_3d_scene.gd`
- `godot-animation/assets/test_animation_states.gd`
- `godot-audio/assets/check_audio_buses.gd`
- `godot-gdscript/assets/check_scripts_compile.gd`
- `godot-nodes-scenes/scripts/check_godot_project.py` (solo librería estándar Python)
- `platformer/scripts/jump_tuner.py` (solo librería estándar Python)

**Desde `EL4CTEO/blender-skills` (31 — incluye `_bpyx.py` por carpeta):**
- `blender-asset-qa/scripts/{_bpyx.py, qa_check.py, review_shots.py}`
- `blender-core/scripts/{_bpyx.py, env_report.py, run_in_blender.py}`
- `blender-environment-kits/scripts/{_bpyx.py, kit_check.py, scatter.py, terrain.py}`
- `blender-export-pipelines/scripts/{_bpyx.py, check_export.py, export_asset.py}`
- `blender-hardsurface-modeling/scripts/{_bpyx.py, apply_stack.py}`
- `blender-lighting-lookdev/scripts/{_bpyx.py, turntable.py}`
- `blender-pbr-materials/scripts/{_bpyx.py, build_pbr_material.py, decal.py, smart_material.py}`
- `blender-pipeline-automation/scripts/{_bpyx.py, batch_process.py}`
- `blender-retopology-uv/scripts/{_bpyx.py, auto_retopo.py, texel_density.py, uv_pack.py}`
- `blender-scene-setup/scripts/{_bpyx.py, scene_audit.py}`
- `blender-stylized-npr/scripts/{_bpyx.py, toon_setup.py}`

---

## 5. Texto completo Apache License 2.0 (`awesome-gamedev-agent-skills`)

```text
                                 Apache License
                           Version 2.0, January 2004
                        http://www.apache.org/licenses/

   TERMS AND CONDITIONS FOR USE, REPRODUCTION, AND DISTRIBUTION

   1. Definitions.

      "License" shall mean the terms and conditions for use, reproduction,
      and distribution as defined by Sections 1 through 9 of this document.

      "Licensor" shall mean the copyright owner or entity authorized by
      the copyright owner that is granting the License.

      "Legal Entity" shall mean the union of the acting entity and all
      other entities that control, are controlled by, or are under common
      control with that entity. For the purposes of this definition,
      "control" means (i) the power, direct or indirect, to cause the
      direction or management of such entity, whether by contract or
      otherwise, or (ii) ownership of fifty percent (50%) or more of the
      outstanding shares, or (iii) beneficial ownership of such entity.

      "You" (or "Your") shall mean an individual or Legal Entity
      exercising permissions granted by this License.

      "Source" form shall mean the preferred form for making modifications,
      including but not limited to software source code, documentation
      source, and configuration files.

      "Object" form shall mean any form resulting from mechanical
      transformation or translation of a Source form, including but
      not limited to compiled object code, generated documentation,
      and conversions to other media types.

      "Work" shall mean the work of authorship, whether in Source or
      Object form, made available under the License, as indicated by a
      copyright notice that is included in or attached to the work
      (an example is provided in the Appendix below).

      "Derivative Works" shall mean any work, whether in Source or Object
      form, that is based on (or derived from) the Work and for which the
      editorial revisions, annotations, elaborations, or other modifications
      represent, as a whole, an original work of authorship. For the purposes
      of this License, Derivative Works shall not include works that remain
      separable from, or merely link (or bind by name) to the interfaces of,
      the Work and Derivative Works thereof.

      "Contribution" shall mean any work of authorship, including
      the original version of the Work and any modifications or additions
      to that Work or Derivative Works thereof, that is intentionally
      submitted to Licensor for inclusion in the Work by the copyright owner
      or by an individual or Legal Entity authorized to submit on behalf of
      the copyright owner. For the purposes of this definition, "submitted"
      means any form of electronic, verbal, or written communication sent
      to the Licensor or its representatives, including but not limited to
      communication on electronic mailing lists, source code control systems,
      and issue tracking systems that are managed by, or on behalf of, the
      Licensor for the purpose of discussing and improving the Work, but
      excluding communication that is conspicuously marked or otherwise
      designated in writing by the copyright owner as "Not a Contribution."

      "Contributor" shall mean Licensor and any individual or Legal Entity
      on behalf of whom a Contribution has been received by Licensor and
      subsequently incorporated within the Work.

   2. Grant of Copyright License. Subject to the terms and conditions of
      this License, each Contributor hereby grants to You a perpetual,
      worldwide, non-exclusive, no-charge, royalty-free, irrevocable
      copyright license to reproduce, prepare Derivative Works of,
      publicly display, publicly perform, sublicense, and distribute the
      Work and such Derivative Works in Source or Object form.

   3. Grant of Patent License. Subject to the terms and conditions of
      this License, each Contributor hereby grants to You a perpetual,
      worldwide, non-exclusive, no-charge, royalty-free, irrevocable
      (except as stated in this section) patent license to make, have made,
      use, offer to sell, sell, import, and otherwise transfer the Work,
      where such license applies only to those patent claims licensable
      by such Contributor that are necessarily infringed by their
      Contribution(s) alone or by combination of their Contribution(s)
      with the Work to which such Contribution(s) was submitted. If You
      institute patent litigation against any entity (including a
      cross-claim or counterclaim in a lawsuit) alleging that the Work
      or a Contribution incorporated within the Work constitutes direct
      or contributory patent infringement, then any patent licenses
      granted to You under this License for that Work shall terminate
      as of the date such litigation is filed.

   4. Redistribution. You may reproduce and distribute copies of the
      Work or Derivative Works thereof in any medium, with or without
      modifications, and in Source or Object form, provided that You
      meet the following conditions:

      (a) You must give any other recipients of the Work or
          Derivative Works a copy of this License; and

      (b) You must cause any modified files to carry prominent notices
          stating that You changed the files; and

      (c) You must retain, in the Source form of any Derivative Works
          that You distribute, all copyright, patent, trademark, and
          attribution notices from the Source form of the Work,
          excluding those notices that do not pertain to any part of
          the Derivative Works; and

      (d) If the Work includes a "NOTICE" text file as part of its
          distribution, then any Derivative Works that You distribute must
          include a readable copy of the attribution notices contained
          within such NOTICE file, excluding those notices that do not
          pertain to any part of the Derivative Works, in at least one
          of the following places: within a NOTICE text file distributed
          as part of the Derivative Works; within the Source form or
          documentation, if provided along with the Derivative Works; or,
          within a display generated by the Derivative Works, if and
          wherever such third-party notices normally appear. The contents
          of the NOTICE file are for informational purposes only and
          do not modify the License. You may add Your own attribution
          notices within Derivative Works that You distribute, alongside
          or as an addendum to the NOTICE text from the Work, provided
          that such additional attribution notices cannot be construed
          as modifying the License.

      You may add Your own copyright statement to Your modifications and
      may provide additional or different license terms and conditions
      for use, reproduction, or distribution of Your modifications, or
      for any such Derivative Works as a whole, provided Your use,
      reproduction, and distribution of the Work otherwise complies with
      the conditions stated in this License.

   5. Submission of Contributions. Unless You explicitly state otherwise,
      any Contribution intentionally submitted for inclusion in the Work
      by You to the Licensor shall be under the terms and conditions of
      this License, without any additional terms or conditions.
      Notwithstanding the above, nothing herein shall supersede or modify
      the terms of any separate license agreement you may have executed
      with Licensor regarding such Contributions.

   6. Trademarks. This License does not grant permission to use the trade
      names, trademarks, service marks, or product names of the Licensor,
      except as required for reasonable and customary use in describing the
      origin of the Work and reproducing the content of the NOTICE file.

   7. Disclaimer of Warranty. Unless required by applicable law or
      agreed to in writing, Licensor provides the Work (and each
      Contributor provides its Contributions) on an "AS IS" BASIS,
      WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or
      implied, including, without limitation, any warranties or conditions
      of TITLE, NON-INFRINGEMENT, MERCHANTABILITY, or FITNESS FOR A
      PARTICULAR PURPOSE. You are solely responsible for determining the
      appropriateness of using or redistributing the Work and assume any
      risks associated with Your exercise of permissions under this License.

   8. Limitation of Liability. In no event and under no legal theory,
      whether in tort (including negligence), contract, or otherwise,
      unless required by applicable law (such as deliberate and grossly
      negligent acts) or agreed to in writing, shall any Contributor be
      liable to You for damages, including any direct, indirect, special,
      incidental, or consequential damages of any character arising as a
      result of this License or out of the use or inability to use the
      Work (including but not limited to damages for loss of goodwill,
      work stoppage, computer failure or malfunction, or any and all
      other commercial damages or losses), even if such Contributor
      has been advised of the possibility of such damages.

   9. Accepting Warranty or Additional Liability. While redistributing
      the Work or Derivative Works thereof, You may choose to offer,
      and charge a fee for, acceptance of support, warranty, indemnity,
      or other liability obligations and/or rights consistent with this
      License. However, in accepting such obligations, You may act only
      on Your own behalf and on Your sole responsibility, not on behalf
      of any other Contributor, and only if You agree to indemnify,
      defend, and hold each Contributor harmless for any liability
      incurred by, or claims asserted against, such Contributor by reason
      of your accepting any such warranty or additional liability.

   END OF TERMS AND CONDITIONS

   APPENDIX: How to apply the Apache License to your work.

      To apply the Apache License to your work, attach the following
      boilerplate notice, with the fields enclosed by brackets "[]"
      replaced with your own identifying information. (Don't include
      the brackets!)  The text should be enclosed in the appropriate
      comment syntax for the file format. We also recommend that a
      file or class name and description of purpose be included on the
      same "printed page" as the copyright notice for easier
      identification within third-party archives.

   Copyright 2026 Abhishek Barali and the awesome-gamedev-agent-skills contributors

   Licensed under the Apache License, Version 2.0 (the "License");
   you may not use this file except in compliance with the License.
   You may obtain a copy of the License at

       http://www.apache.org/licenses/LICENSE-2.0

   Unless required by applicable law or agreed to in writing, software
   distributed under the License is distributed on an "AS IS" BASIS,
   WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
   See the License for the specific language governing permissions and
   limitations under the License.

```
