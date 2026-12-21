# 4. Mecánica Subyacente

## 4.1 Mapa de módulos

| Paquete | Responsabilidad |
| :--- | :--- |
| `application.workspace` | Monta la federación, ejecuta la demostración, mantiene el registro. Sin Qt. |
| `federation.assembly` | Propuestas, posiciones y decisiones. Sin recuento. |
| `federation.mandate` | Mandatos de delegados sorteados de una decisión adoptada; revocación; conclusión. |
| `federation.network` | Unidades y federaciones. Adhesión y salida. Rechaza cualquier mando. |
| `federation.agreements` | Propone un acuerdo a todas las unidades de una federación y lee la situación de cada una. |
| `federation.arbitration` | Panel sorteado con el consentimiento de ambas partes; laudo solo con consentimiento pleno. |
| `federation.defence` | Compromisos voluntarios de defensa comunal y de ayuda mutua. |
| `lottery` | Señal de compromiso y revelación, DRBG, raíz de Merkle, cuotas de Hamilton, sorteos, descanso del ciclo. |
| `economy.productive_association` | Miembros, excedente igual, saldo a trasladar, verificación de usufructo. |
| `economy.delegate_protection` | Suspensión, compensación por el ingreso anterior corregido por precios, reintegración. |
| `knowledge` | Matrices dispersas, informe técnico consultivo, registro de aprendizaje abierto. |
| `charter` | Los doce principios rechazados. |

## 4.2 Consentimiento

`Assembly.resolve` lee las posiciones de los miembros.

- Todo miembro debe tener una posición. Una ronda incompleta genera un error.
- El consentimiento y la reserva son vinculantes. La abstención no lo es.
- Una objeción con rondas restantes devuelve la propuesta como `RETURNED_FOR_AMENDMENT`. Las posiciones se limpian y la propuesta se enmienda.
- Tras el límite de rondas, los objetores quedan eximidos. El estado es `ADOPTED_WITH_EXEMPTIONS`.

Una decisión lleva un hash de su contenido, para que el registro pueda verificarse después.

## 4.3 Sorteo

`draw_by_lot` recibe el conjunto de candidatos, el número de plazas y una señal. La señal es de compromiso y revelación: cada fuente publica un compromiso y luego revela su semilla. Se requieren al menos tres fuentes. La semilla alimenta un generador HMAC en modo contador. Un paso de muestreo por rechazo elimina el sesgo. El sorteo devuelve una prueba con la raíz de Merkle del conjunto y del resultado, y `verify_lottery_proof` la recalcula.

## 4.4 Delegados

Un mandato solo puede emitirse de una decisión adoptada con el alcance `MANDATE`. El conjunto de candidatos son los voluntarios que no están en descanso. Un delegado sorteado en un ciclo no puede ser sorteado en el ciclo siguiente. La asamblea que lo envió puede revocar el mandato; ningún otro órgano puede.

## 4.5 Excedente

`distribute_period_surplus` usa `Decimal` con redondeo hacia abajo. La parte igual por miembro es el beneficio neto distribuible dividido entre el número de miembros elegibles, hasta el céntimo. El resto pasa al período siguiente. Un período sin excedente también produce un recibo. El recibo lleva un hash.

## 4.6 Protección del delegado

La suspensión registra el ingreso anterior y el índice de precios de entrada. La compensación es el ingreso anterior multiplicado por la razón entre el índice actual y el de entrada, sin prima, redondeada al céntimo. Un intento de remoción antes del fin del período de estabilidad genera un error, salvo que se pruebe una falta grave.

## 4.7 Rechazos

`count_votes` siempre genera `VotingRefusedError`. `command` siempre genera `AuthorityRefusedError`. El rechazo se registra en el log con su tipo y su motivo. Son los dos únicos caminos que alguien podría esperar que existieran, y existen para rechazar.

## 4.8 Reglas de código limpio

`audit_clean_code_compliance` tokeniza cada archivo Python. Falla ante cualquier comentario y cualquier docstring. `audit_project_integrity` comprueba que los archivos obligatorios existen.
