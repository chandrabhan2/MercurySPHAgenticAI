# MercurySPH Numerical Parameter API

## 1. Scope

Reference for numerical parameters supported by the standard MercurySPH driver interface. Framework support does not guarantee availability in a particular driver. Actual availability, defaults and effective behaviour depend on the driver's argument parser, initialisation, solver configuration and callbacks.

## 2. Numerical parameters

| CLI argument | Meaning | Type / unit | Standard driver default | Documented admissible values |
|---|---|---|---|---|
| `-fluidSpeedOfSound` | Numerical speed of sound | Real, m/s | 10.0 | > 0 |
| `-fluidDensityRatioExponent` | EOS exponent | Real, dimensionless | 7.0 | > 0; nonlinear EOS only |
| `-SPHParticleRadius` | Fluid particle radius | Real, m | 0.005 | > 0 |
| `-ghostParticleRadius` | Ghost particle radius | Real, m | 0.005 | > 0; ghost boundaries only |
| `-smoothingRatio` | Smoothing length / particle radius | Real, dimensionless | 1.2 | > 0 |
| `-kernelType` | SPH kernel | Enum string | QuinticWendland | CubicSpline, QuinticWendland, QuinticWendland3h |
| `-pressureVariation` | Equation of state | Enum string | Linear | Linear, NonLinear, Nil |
| `-regularisationTechnique <mode> <parameter>` | Rheological regularisation | Integer, real | 1 20.0 | Mode 0 or 1; parameter > 0 |
| `-densityUpdateMode <mode> <steps> [deltaIterations]` | Density update scheme | Integers | 3 0 1 | See Section 4 |
| `-deltaCoefficient` | Density diffusion coefficient | Real, dimensionless | 0.1 | >= 0; delta-SPH only |
| `-adaptiveTimeStep` | Time-step calculation mode | Integer | 0 | 0 or 1 |

The limits above are documented admissibility constraints, not necessarily enforced by the reference parser or sufficient for numerical stability. No finite upper bounds for the real-valued parameters are specified in the source guide. Standard defaults are not necessarily the actual driver defaults.

## 3. C++ API mapping

| Parameter | C++ API | Applicability / dependencies |
|---|---|---|
| Numerical speed of sound | `SPHSpecies::setSpeedOfSound(c0)` | Depends on expected flow velocity and compressibility requirements |
| EOS exponent | `SPHSpecies::setDensityRatioExponent(gamma)` | NonLinear EOS only |
| Fluid particle radius | `SPHParticle::setRadius(radius)` | Particle placement and represented volume are driver-dependent |
| Ghost particle radius | `GhostSPHParticle::setRadius(radius)` | Ghost boundaries only; placement and represented volume are driver-dependent |
| Smoothing ratio | `SPHSpecies::setSmoothingRatio(ratio)` | h = radius * ratio; not necessarily h / particle spacing |
| Kernel | `sphKernel_.setKernelType(SPHKernel::KernelType)`; `SPHSpecies::setKernel(sphKernel_)` | Selected kernel must be assigned to relevant species |
| EOS | `setPressureVariation(PressureVariation)` | Nil gives zero fluid EOS pressure |
| Regularisation | `SPHSpecies::setRegularisationTechnique(technique)` | See Section 4 |
| Regularisation parameter | `SPHSpecies::setRegularisationEps(eps)` or `SPHSpecies::setPapanastasiouM(m)` | Depends on selected regularisation method |
| Density update | `densityParameters_.addPhase(mode, steps, deltaIterations)` | Density phases execute in order |
| Density diffusion | `densityParameters_.setDeltaCoefficient(delta)` | CONTINUITY_PLUS_DELTA only |
| Time step | `setTimeStep(computeSPHTimeStep(h, fluidSpecies))` | Adaptive mode requires implementation in `computeOneTimeStep()` |

## 4. Discrete options and argument dependencies

### Regularisation

`-regularisationTechnique <mode> <parameter>`

| Mode | Technique | Parameter | Limit |
|---|---|---|---|
| 0 | BercovierEngelman | epsilon, s^-1 | > 0 |
| 1 | Papanastasiou | m, s | > 0 |

The species-level defaults documented in the source are epsilon = 0.01 and m = 10 s; the  driver default is mode 1 with m = 20 s. Regularisation is relevant to yield-stress rheology.

### Density update

`-densityUpdateMode <mode> <steps> [deltaIterations]`

| Mode | Method | Required arguments |
|---|---|---|
| 0 | DENSITY_SUMMATION | mode, steps |
| 1 | SHEPARD_CORRECTION | mode, steps |
| 2 | CONTINUITY_ONLY | mode, steps |
| 3 | CONTINUITY_PLUS_DELTA | mode, steps, deltaIterations |

- `steps`: integer; <= 0 holds the phase indefinitely.
- `deltaIterations`: positive integer, required only for mode 3.
- Continuity methods require an initialised density field or an initial summation phase.
- `densityParameters_.setCyclic(true)` repeats a schedule with finite phases; the final phase repeats by default otherwise.
- `-deltaCoefficient` affects only delta-SPH.

### Time-step mode

- `-adaptiveTimeStep 0`: fixed time step.
- `-adaptiveTimeStep 1`: adaptive time step, provided the driver implements the adaptive callback.
- The reference driver computes the initial time step using the smaller particle radius multiplied by the smoothing ratio.
- No direct time-step magnitude or time-step multiplier CLI is documented in the source guide.

## 5. Additional numerical APIs without a documented standard CLI

| Capability | C++ API / implementation | Documented constraints |
|---|---|---|
| Artificial viscosity switch | `Mercury3DSPH::setArtificialViscosity(bool)` (reference comments) | Boolean; default policy is disabled |
| Artificial viscosity coefficients | `SPHNormalSpecies::ArtificialViscosityParameters`; species `setArtificialViscosity(av)` | alpha (linear), beta (quadratic), eps > 0; no coefficient ranges specified for alpha or beta |
| Density schedule cycling | `densityParameters_.setCyclic(bool)` | All phases finite for cyclic scheduling |
| Direct time-step setting | `setTimeStep(dt)` | Positive finite time step |
| Particle represented volume | `setMassGeometricFactor(representedVolume / radius^3)` | Depends on placement geometry |

The reference guide contains inconsistent artificial-viscosity switch spellings and setup descriptions. The exact switch API requires source-code verification before use. These capabilities are not established as runtime-tunable CLI options by the guide.

## 6. Simulation controls (not numerical discretisation parameters)

| CLI argument | Meaning | Standard default | Limit |
|---|---|---|---|
| `-tmax` | End time, s | Case-dependent | > 0 |
| `-threads` | OpenMP thread count | 5 | Positive integer |
| `-outputInterval` | Requested physical output interval, s | 0.1 | > 0 |

The reference parser does not explicitly handle these arguments and delegates unrecognised arguments to the base class. Inherited availability is not established by the reference parser alone. In particular, `-outputInterval` is documented but not explicitly connected to `outputInterval_` by that parser. Fixed save counts do not guarantee fixed physical-time output under adaptive stepping.

## 7. Driver availability

| Status | Meaning |
|---|---|
| CLI_AVAILABLE | Argument is parsed by the driver or a confirmed inherited parser and reaches the relevant configuration |
| SOURCE_ONLY | Parameter is configured in source but no effective runtime argument is established |
| INACTIVE | Parameter is implemented but has no effect under the selected configuration |
| NOT_IMPLEMENTED | Capability is absent from the driver |
| UNCONFIRMED | Available evidence does not establish support or effective behaviour |

A declared member variable or documented CLI argument alone does not establish effective runtime tunability.

## 8. Example command-line configurations

`./MySPHCase` denotes a compiled driver implementing the corresponding standard arguments. Values below illustrate syntax, not validated numerical recommendations. Physical parameters remain unchanged.

### Example 1: Particle resolution and kernel

```bash
./MySPHCase -SPHParticleRadius 0.0025 -ghostParticleRadius 0.0025 -smoothingRatio 1.2 -kernelType QuinticWendland
```

### Example 2: Nonlinear EOS and Papanastasiou regularisation

```bash
./MySPHCase -pressureVariation NonLinear -fluidSpeedOfSound 20.0 -fluidDensityRatioExponent 7.0 -regularisationTechnique 1 40.0
```

Applicable when the driver supports nonlinear EOS and Papanastasiou regularisation for the selected rheology.

### Example 3: Density diffusion and adaptive time stepping

```bash
./MySPHCase -densityUpdateMode 3 0 2 -deltaCoefficient 0.1 -adaptiveTimeStep 1
```

Selects continuity plus delta, an indefinite density phase, two delta iterations and adaptive stepping. Effective behaviour depends on the implemented density schedule and adaptive callback.

## 9. Source and verification status

Extracted from the supplied MercurySPH driver development Layout. No independent MercurySPH repository inspection or compilation was performed. The source guide's documented limits and defaults are retained; discrepancies between the guide and reference implementation are identified rather than silently resolved. The reference parser's argument-index advancement convention also requires verification before relying on multi-argument commands.
