# Manual de anotación audiovisual de penaltis · Versión 1.0 (OP-07.02 / V02)

Fecha: 2026-12-16 · Estado: Versión 1.0 para calibración (10–20 casos diversos antes de congelar)

## 1. Principio rector: abstenerse antes que adivinar

- Solo anotar campos **directamente visibles** en el material autorizado.
- Nunca deducir el lado del portero a partir del lado del balón ni la altura desde una toma oblicua sin referencias claras.
- Nunca dejar valores preseleccionados por defecto en la interfaz de anotación.

## 2. Orientación y perspectiva canónica

- **Perspectiva canónica:** lanzador situado en el punto de penalti mirando hacia la portería (`left` = izquierda del lanzador, `right` = derecha del lanzador, `center` = centro).
- **Cámaras alternativas:** registrar siempre `camera_angle` (`behind_taker`, `behind_goal`, `broadcast_side`, `inverted_mirror`, `unknown`). Si la imagen está espejada o tras la red, comprobar marcas del campo antes de convertir; si hay duda, anotar `camera_insufficient`.

## 3. Variables del balón

- `ball_side`: `left` | `center` | `right` | `not_visible` | `occluded` | `camera_insufficient`.
- `ball_height`: `low` (tercio inferior, 0–1/3) | `center` (tercio medio, 1/3–2/3) | `high` (tercio superior, 2/3–1) | `not_visible` | `camera_insufficient`.
- `ball_target`: `goal_inside` | `post` | `crossbar` | `off_target` | `intercepted_before_line` | `not_visible`.
- Coordenadas normalizadas opcionales (`x` de poste izquierdo 0 a poste derecho 1; `y` de suelo 0 a larguero 1): solo si hay calibración visible del plano de gol.

## 4. Variables del guardameta (separadas del balón)

- `keeper_first_step`: primer desplazamiento o amago (`left`, `right`, `none`, `not_visible`). Un amago inicial contrario **no** cambia la acción principal.
- `keeper_main_action`: dirección principal del tronco hasta el contacto o paso del balón (`left`, `right`, `stay_center`, `not_visible`, `occluded`, `camera_insufficient`). Si el portero sale de cuadro, anotar `not_visible`, nunca `stay_center`.
- `keeper_technique`: `dive`, `step`, `foot_block`, `stand`, `not_visible`.
- `keeper_contact`: `yes`, `no`, `not_visible`.

## 5. Protocolo de doble revisión ciega (`V03` y `V04`)

1. Dos anotadores independientes etiquetan los mismos casos en `BlindAnnotationStore` sin ver el borrador ajeno hasta el cierre.
2. Una anotación única se conserva etiquetada como `single_observation_only` (nunca como doble revisión).
3. Antes de arbitrar discrepancias, calcular acuerdo bruto, matriz de confusión, tasa de abstenciones y **kappa de Cohen**. Umbrales propuestos para adopción en pares observables: acuerdo >= 90 % y kappa >= 0,80.
