# MercurySPH driver development Layout

Use this guide to write a C++ case under `Drivers/SPH/`. Derive from `Mercury3DSPH`, include `SPH/Mercury3DSPH.h`, and override `setupInitialConditions()`. Use `actionsBeforeTimeStep()` for moving boundaries, particle removal or custom measurements. Follow the adaptive stepping pattern below when required.

## Mandatory rules for the source code agent

- Create or modify only the requested C++ driver under `Drivers/SPH/`. Preserve unrelated code. Do not read or modify CMakeLists.txt, Makefiles or core implementation files. If a required API is uncertain, consult one relevant existing driver or report the uncertainty; do not invent APIs or scan the entire repository.
- Use SI units. Distinguish experimental inputs, numerical choices and derived quantities. Do not silently invent missing physical inputs; report them to the orchestrator. Explicitly document numerical defaults and assumptions.
- Use the reference implementation for structure, not for universal physical settings. Geometry, gravity, boundary conditions, particle placement and measurements must match the requested case.
- Expose common parameters through a consistent command-line interface. Initialise defaults before parsing arguments; validate all inputs before generating particles. 
- The source code agent writes the driver and reports its path, supported arguments, defaults, assumptions and unresolved inputs. Compilation and execution belong to the simulation agent. Never claim compilation or validation succeeded without evidence.

## Required driver structure

1. License and required headers.
2. Class derived from `Mercury3DSPH`.
3. `setupInitialConditions()`: validate inputs; define geometry and domain; configure solver and density schedule; register species; calculate time step; generate particles and boundaries; report initial configuration.
4. Time-step callbacks only when required by the case.
5. Public setters and `readNextArgument()`.
6. Private helpers and member variables grouped by geometry, physical inputs, numerical inputs and internal state.
7. `main()`: initialise defaults, parse arguments, configure outputs, and solve.

## Standard user-facing parameter contract

The following names are the proposed interface for newly generated drivers, not a guarantee of existing library support. Implement missing options in the driver. The Couette reference below implements only a subset; extend it as required. Do not advertise an option that is not implemented.

| Argument | Meaning / unit | Validation / applicability |
| --- | --- | --- |
| `-fluidEqDensity` | Reference density, kg/m³ | > 0 |
| `-fluidViscosity` | Dynamic/plastic viscosity, Pa·s | >= 0; Newtonian/Bingham |
| `-fluidYieldStress` | Yield stress, Pa | >= 0; zero for Newtonian |
| `-rheologyModel` | Newtonian, Bingham or HerschelBulkley | Implement explicit mapping; Newtonian may use Bingham with zero yield stress |
| `-hbConsistencyIndex` | Consistency, Pa·sⁿ | >= 0; HB only |
| `-hbExponent` | Flow index n | > 0; HB only |
| `-gravity` | Three components, m/s² | Verify inherited syntax or implement |
| `-fluidSpeedOfSound` | Numerical sound speed, m/s | > 0 |
| `-fluidDensityRatioExponent` | EOS exponent | > 0; nonlinear EOS |
| `-SPHParticleRadius` | Fluid radius, m | > 0 |
| `-ghostParticleRadius` | Ghost radius, m | > 0 when ghosts used |
| `-smoothingRatio` | h / radius | > 0; not h / spacing |
| `-kernelType` | CubicSpline, QuinticWendland, QuinticWendland3h | Explicit mapping |
| `-pressureVariation` | Linear, NonLinear, Nil | Explicit mapping |
| `-regularisationTechnique <mode> <parameter>` | 0: BE ε (s⁻¹); 1: Papanastasiou m (s) | Positive parameter |
| `-densityUpdateMode <mode> <steps> [deltaIterations]` | 0–3 as defined below | Integer steps; positive integer iterations for mode 3 |
| `-deltaCoefficient` | Density diffusion coefficient | Nonnegative; delta-SPH only |
| `-setNoSlipAllowed` | 0 or 1 | Ghost boundaries only |
| `-adaptiveTimeStep` | 0 or 1 | Implement if supported by case |
| `-outputInterval` | Requested output interval, s | > 0 |
| `-tmax` | End time, s | > 0; inherited option |
| `-threads` | OpenMP thread count | Positive integer; verify inherited syntax or implement |
| `-writeVTK` | 0 or 1 | Output control |

Expose case-specific geometry, initial velocities, boundary motion and other physical inputs separately. Expose artificial viscosity coefficients when enabled. Reject malformed, nonfinite or out-of-range arguments. Do not expose inactive parameters as though they affect the solution. Document every supported option and its default.

## Default policy

Set solver choices explicitly. The original guide contained conflicting library defaults for kernel and EOS; their actual defaults are unverified. The reference Couette case explicitly selects Linear EOS, QuinticWendland, Bingham, Papanastasiou and continuity plus delta after one summation step. These are example choices, not universal recommendations. Select settings appropriate to the requested physics and record them. Artificial viscosity is disabled unless justified.

## Solver setup

| API | Use in a case |
| --- | --- |
| `setXMin`, `setXMax`, `setYMin`, `setYMax`, `setZMin`, `setZMax` | Set domain bounds to cover the initial geometry, including boundary samples. |
| `setPressureVariation(PressureVariation)` | Choose `Mercury3DSPH::PressureVariation::NonLinear` (Tait EOS), `Linear`, or `Nil` (zero fluid EOS pressure). Set gravity to zero for a shear-only case. |
| `setNoSlipAllowed(bool)` | Use `true` (default) for no slip at ghost walls or `false` to skip fluid–ghost shear. |
| `sphKernel_.setKernelType(SPHKernel::KernelType)` | Choose `CubicSpline` (support 2h), `QuinticWendland` (2h), or `QuinticWendland3h` (3h). Call `setKernel(sphKernel_)` on each material before inserting particles. |
| `setTimeStep(computeSPHTimeStep(h, fluidSpecies))` | Estimate and apply a time step in seconds. Supply a representative smoothing length, typically the smallest in the case. For adaptive stepping, follow the verified `computeOneTimeStep()` pattern. |
| `areParticlesRemoved(interval)` | Use when deleting particles during a run. Pass `1` for removal every step or the matching positive interval for scheduled removal. |
| `setName`, `setGravity`, `setTimeMax`, `setSaveCount`, `solve(argc, argv)` | Set the output name, gravity, end time, and output cadence in steps, then run. |

## Material setup

Configure a `SPHSpecies`, register it with `speciesHandler.copyAndAddObject(material)`, and use the returned pointer for `particle.setSpecies(...)`. Register a separate ghost material if its parameters differ from the fluid.

| API on `SPHSpecies` | Case parameter |
| --- | --- |
| `setEquilibriumDensity(rho0)`, `getEquilibriumDensity()` | Positive reference density in kg/m³. Use the getter to seed particle density. |
| `setDensityRatioExponent(gamma)` | Positive exponent for the nonlinear EOS. |
| `setSpeedOfSound(c0)` | Numerical sound speed in m/s. |
| `setSmoothingRatio(ratio)` | Positive ratio `h / particleRadius`. Placement spacing can differ from radius. |
| `setKernel(sphKernel_)` | Use the solver's selected kernel for the material. |
| `setViscosity(mu)`, `setYieldStress(tau)` | Plastic viscosity in Pa·s and yield stress in Pa. The default Bingham model with zero yield stress gives Newtonian viscosity. |
| `setRegularisationTechnique(technique)` | Choose `SPHNormalSpecies::RegularisationTechnique::BercovierEngelman` (default) or `Papanastasiou`. |
| `setRegularisationEps(eps)`, `setPapanastasiouM(m)` | Set the parameter for the chosen regularisation. Use positive ε in s⁻¹ for Bercovier–Engelman (default 0.01) or m in seconds for Papanastasiou (default 10). |
| `setRheology(params)` | For a Herschel–Bulkley case, fill `SPHNormalSpecies::SPHRheologyParameters` with `model = SPHNormalSpecies::RheologyModel::HerschelBulkley`, `hbConsistencyIndex` (Pa·sⁿ), `n` (> 0), `yieldStress`, and the regularisation settings above. |
| `setArtificialViscosity(params)` | Optional. Fill `SPHNormalSpecies::ArtificialViscosityParameters` with `alpha`, `beta`, and `eps`. Enable it on the solver separately with `setArtificialViscosity(true)`, as in the dam-break case. |

## Density schedule

Configure `densityParameters_.addPhase(DensityParameters::StepMode mode, int steps = 1, std::size_t deltaIterations = 1)` in setup. Phases run in order. A phase with `steps <= 0` runs indefinitely. The final phase repeats by default. Call `densityParameters_.setCyclic(true)` to repeat the whole schedule when all phases have finite lengths.

| Mode | When to use it |
| --- | --- |
| `DENSITY_SUMMATION` | Kernel-weighted mass summation. |
| `SHEPARD_CORRECTION` | Renormalised summation and the default density update. |
| `CONTINUITY_ONLY` | Evolve an initialised density field. Seed it explicitly or begin with a summation phase. |
| `CONTINUITY_PLUS_DELTA` | Continuity with density diffusion. Pass the iteration count to `addPhase` and optionally set the diffusion coefficient with `densityParameters_.setDeltaCoefficient(delta)` (default 0.1). |

## Particle placement and boundaries

- Use `SPHParticle` for fluid and `GhostSPHParticle` for solid boundary samples. Configure each prototype with `setSpecies`, `setRadius`, `setPosition`, `setVelocity`, and `setSPHDensity`. Insert each sample with `particleHandler.copyAndAddObject(particle)`.
- Use `setMassGeometricFactor(representedVolume / radius³)` when the placement determines the particle volume. For a rectangular grid, the volume is `dx * dy * dz`. Use `getSmoothingLength()` to retrieve `radius * smoothingRatio`.
- Place ghost particles in layers along solid boundaries. Use their velocity to prescribe wall motion. See the binary collision case for a stationary ghost bed and Couette for moving layers.
- For a periodic direction, include `Boundaries/SPHPeriodicBoundary.h`, call `boundary.set(normal, min, max)`, and register it with `boundaryHandler.copyAndAddObject(boundary)`. See Couette for two periodic directions.

## Reference implementation: Couette flow

Save as `Drivers/SPH/MySPHCase.cpp` only when creating this example. This is a planar periodic Couette case, not a universal starter geometry. Do not copy its moving top plate, zero gravity, periodic directions or dimensions into unrelated cases. The example is a structural reference and has not been compiled against the current repository.

```cpp
// This file is part of the MercuryDPM project (https://www.mercurydpm.org).
// Copyright (c), The MercuryDPM Developers Team. All rights reserved.
// License: BSD 3-Clause License; see the LICENSE file in the root directory.

#include <cmath>
#include <algorithm>
#include <cstring>
#include <cstdlib>
#include <stdexcept>
#include <string>
#include <limits>
#include "SPH/Mercury3DSPH.h"
#include "Species/SPHSpecies.h"
#include "Particles/SPHParticle.h"
#include "Particles/GhostSPHParticle.h"
#include "SPH/SPHDensityParameters.h"
#include "Boundaries/SPHPeriodicBoundary.h"

class MySPHCase : public Mercury3DSPH
{
public:
    void setupInitialConditions() override
    {
        if (!(fluidEqDensity_ > 0 && fluidDensityRatioExponent_ > 0 &&
              fluidSpeedOfSound_ > 0 && SPHParticleRadius_ > 0 &&
              ghostParticleRadius_ > 0 && smoothingRatio_ > 0 &&
              fluidViscosity_ >= 0 && fluidYieldStress_ >= 0 &&
              regularisationParameter_ > 0 && outputInterval_ > 0))
            throw std::invalid_argument("Invalid SPH input parameters");
        const Mdouble xmin = -Mdouble(0.5) * length_, xmax = Mdouble(0.5) * length_;
        const Mdouble ymin = -Mdouble(0.5) * width_,  ymax = Mdouble(0.5) * width_;

        // The particle radius selects the nominal resolution. Fluid and ghost
        // centers straddle each interface symmetrically by half a lattice spacing.
        const Mdouble particleSpacing = std::min(SPHParticleRadius_, ghostParticleRadius_);

        const int nX = std::max(1, static_cast<int>(std::lround(length_ / particleSpacing)));
        const Mdouble dx = length_ / nX; 
        const int nY = std::max(1, static_cast<int>(std::lround(width_ / particleSpacing)));
        const Mdouble dy = width_ / nY; 
        const int nZ = std::max(1, static_cast<int>(std::lround(height_ / particleSpacing)));
        const Mdouble dz = height_ / nZ;
        const Mdouble halfDz = dz / 2.0;

        // Increase the number of layers when increasing the kernel support.
        // Sample the solid surfaces that the fluid can reach. For a free
        // surface above the fluid, omit the top ghost plate.
        // Ghost layers
        const int nGhostLayers = std::max(1, static_cast<int>(std::ceil(
            2.0 * std::max(SPHParticleRadius_, ghostParticleRadius_) * smoothingRatio_ / dz)));

        // Leave half a spacing between each outer ghost layer and the domain edge.
        const Mdouble zmin = -nGhostLayers * dz;
        const Mdouble zmax = height_ + nGhostLayers * dz;

        // Set domain
        setXMin(xmin); setXMax(xmax);
        setYMin(ymin); setYMax(ymax);
        setZMin(zmin); setZMax(zmax);

        // Set other simulation parameters
        //setNoSlipAllowed is used to encfoce a shear force betrween ghost and
        //SPH particles. 'true' applies no slip at the bounadry. 'false' skips fluid–ghost
        // shear.
        Mercury3DSPH::setNoSlipAllowed(true);
        // CubicSpline and QuinticWendland have support 2h. QuinticWendland3h
        // has support 3h. This example explicitly selects QuinticWendland.
        Mercury3DSPH::sphKernel_.setKernelType(SPHKernel::KernelType::QuinticWendland);
        // The pressure in SPH is implented using EOS. Linear EOS is for linear variation.
        // NonLinear option selects nonLinear the Tait EOS.
        // Nil sets the pressure to zero. Nil cab be used to isolate the shear behaviour only.
        // Use zero gravity for Nil. This example explicitly selects Linear.
        Mercury3DSPH::setPressureVariation(Mercury3DSPH::PressureVariation::Linear);
        // Density phases run in order. Start with summation to seed density.
        // DENSITY_SUMMATION is the direct kernel sum.
        // SHEPARD_CORRECTION renormalises that sum.
        // CONTINUITY_ONLY evolves an already initialised density field.
        // CONTINUITY_PLUS_DELTA adds density diffusion. Pass its iteration
        // count as the third addPhase argument. Optionally set the coefficient
        // with densityParameters_.setDeltaCoefficient(0.1).
        // A duration <= 0 holds that phase indefinitely. With finite phases,
        // setCyclic(true) repeats the schedule and false holds the last phase.
        Mercury3DSPH::densityParameters_.addPhase(DensityParameters::StepMode::DENSITY_SUMMATION);
        Mercury3DSPH::densityParameters_.addPhase(densityUpdateMode_, steps_, deltaSPHIterations_);
        Mercury3DSPH::densityParameters_.setCyclic(false);
        
        // --------------------- SPECIES ------------------------------------------------------------
        SPHSpecies* speciesFluid_ = speciesHandler.copyAndAddObject(SPHSpecies());
        SPHSpecies* speciesGhost_ = speciesHandler.copyAndAddObject(SPHSpecies());

        // The speciesFluid will required all the parameters. Preserve this setup pattern, but adapt values and rheology to the case.
        speciesFluid_->setEquilibriumDensity(fluidEqDensity_);
        speciesFluid_->setKernel(sphKernel_);
        speciesFluid_->setDensityRatioExponent(fluidDensityRatioExponent_);
        speciesFluid_->setViscosity(fluidViscosity_);
        speciesFluid_->setYieldStress(fluidYieldStress_);
        speciesFluid_->setSpeedOfSound(fluidSpeedOfSound_);
        speciesFluid_->setSmoothingRatio(smoothingRatio_);
        {
            // Configure SPH rheology model (momentum equation)
            speciesFluid_->setRheologyModel(SPHNormalSpecies::RheologyModel::Bingham);

            if(regularisationTechnique_==SPHNormalSpecies::RegularisationTechnique::Papanastasiou)
            {
                speciesFluid_->setRegularisationTechnique(SPHNormalSpecies::RegularisationTechnique::Papanastasiou);
                speciesFluid_->setPapanastasiouM(regularisationParameter_);
            }
            else
            {
                speciesFluid_->setRegularisationTechnique(SPHNormalSpecies::RegularisationTechnique::BercovierEngelman);
                speciesFluid_->setRegularisationEps(regularisationParameter_);
            }


            // For impacts or rapidly compressing flows, choose alpha (linear),
            // beta (quadratic), and a positive eps (denominator regularisation).
            // Enable the solver switch with Mercury3DSPH::setArtificialViscosity(true).
            SPHNormalSpecies::ArtificialViscosityParameters av;
            av.alpha = 0.0;
            av.beta  = 0.0;
            av.eps   = 0.01; // Example positive value; inactive while AV is disabled.
            speciesFluid_->setArtificialViscosity(av);
        }

        // equation of state parameters and constitutive law parameters for Ghost particles
        speciesGhost_->setEquilibriumDensity(fluidEqDensity_);
        speciesGhost_->setKernel(sphKernel_);
        speciesGhost_->setDensityRatioExponent(fluidDensityRatioExponent_);
        speciesGhost_->setViscosity(fluidViscosity_);
        speciesGhost_->setYieldStress(fluidYieldStress_);
        speciesGhost_->setSpeedOfSound(fluidSpeedOfSound_);
        speciesGhost_->setSmoothingRatio(smoothingRatio_);
        {
            speciesGhost_->setRheologyModel(SPHNormalSpecies::RheologyModel::Bingham);

            if(regularisationTechnique_==SPHNormalSpecies::RegularisationTechnique::Papanastasiou)
            {
                speciesGhost_->setRegularisationTechnique(SPHNormalSpecies::RegularisationTechnique::Papanastasiou);
                speciesGhost_->setPapanastasiouM(regularisationParameter_);
            }
            else
            {
                speciesGhost_->setRegularisationTechnique(SPHNormalSpecies::RegularisationTechnique::BercovierEngelman);
                speciesGhost_->setRegularisationEps(regularisationParameter_);
            }

            // For impacts or rapidly compressing flows, choose alpha (linear),
            // beta (quadratic), and a positive eps (denominator regularisation).
            // Enable the solver switch with Mercury3DSPH::setArtificialViscosity(true).
            // For Couette, leave artificial viscosity off.
            SPHNormalSpecies::ArtificialViscosityParameters av;
            av.alpha = 0.0;
            av.beta  = 0.0;
            av.eps   = 0.01; // Example positive value; inactive while AV is disabled.
            speciesGhost_->setArtificialViscosity(av);
        }

        //Compute the initial time step using the solver API.
        Mdouble dt0 = Mercury3DSPH::computeSPHTimeStep(std::min(ghostParticleRadius_, SPHParticleRadius_)* smoothingRatio_, speciesFluid_);
        if (!std::isfinite(dt0) || dt0 <= 0)
            throw std::runtime_error("Invalid SPH time step");
        setTimeStep(dt0);
        setSaveCount(std::max(1u, static_cast<unsigned>(std::round(outputInterval_ / dt0))));

        // Place one aligned Cartesian layer (no row/layer staggering).
        // This the paericle placment. This Cartesian placement is specific to rectangular geometry.
        auto placeLayerXY = [&](auto& p, const Mdouble z)
        {
            for (int iy = 0; iy < nY; ++iy)
            {
                const Mdouble y = ymin + (iy + 0.5) * dy;

                for (int ix = 0; ix < nX; ++ix)
                {
                    const Mdouble x = xmin + (ix + 0.5) * dx;

                    p.setPosition(Vec3D(x, y, z));
                    particleHandler.copyAndAddObject(p);
                }
            }
        };

        // ---------------- Fluid particles ----------------
        {
            SPHParticle p0;
            p0.setSpecies(speciesFluid_);
            p0.setRadius(SPHParticleRadius_);
            p0.setSPHDensity(speciesFluid_->getEquilibriumDensity());
            p0.setVelocity(Vec3D(0.0, 0.0, 0.0));
            // The factor is represented volume divided by radius cubed.
            p0.setMassGeometricFactor(dx*dy*dz/(SPHParticleRadius_*SPHParticleRadius_*SPHParticleRadius_));

            for (int iz = 0; iz < nZ; ++iz)
            {
                const Mdouble z = halfDz + iz * dz;
                const unsigned before = particleHandler.getSize();
                placeLayerXY(p0, z);
                const unsigned after  = particleHandler.getSize();
                nFluid_ += static_cast<unsigned>(after - before);
            }
        }

        // ---------------- Bottom ghost plate (stationary) ----------------
        {
            GhostSPHParticle g0;
            g0.setSpecies(speciesGhost_);
            g0.setRadius(ghostParticleRadius_);
            g0.setSPHDensity(speciesGhost_->getEquilibriumDensity());
            g0.setVelocity(Vec3D(0.0, 0.0, 0.0));
            // Use the ghost radius and the volume represented by each ghost.
            g0.setMassGeometricFactor(dx*dy*dz/(ghostParticleRadius_*ghostParticleRadius_*ghostParticleRadius_));

            for (int layer = 0; layer < nGhostLayers; ++layer)
            {
                const Mdouble z = -halfDz - layer * dz;
                const unsigned before = particleHandler.getSize();
                placeLayerXY(g0, z);
                const unsigned after  = particleHandler.getSize();
                nGhostBottom_ += static_cast<unsigned>(after - before);
            }
        }

        // ---------------- Top ghost plate (moving) ----------------
        {
            GhostSPHParticle g0;
            g0.setSpecies(speciesGhost_);
            g0.setRadius(ghostParticleRadius_);
            g0.setSPHDensity(speciesGhost_->getEquilibriumDensity());
            g0.setVelocity(Vec3D(0.0, 0.0, 0.0));
            // Use the ghost radius and the volume represented by each ghost.
            g0.setMassGeometricFactor(dx*dy*dz/(ghostParticleRadius_*ghostParticleRadius_*ghostParticleRadius_));

            for (int layer = 0; layer < nGhostLayers; ++layer)
            {
                const Mdouble z = height_ + halfDz + layer * dz;
                const unsigned before = particleHandler.getSize();
                placeLayerXY(g0, z);
                const unsigned after  = particleHandler.getSize();
                nGhostTop_ += static_cast<unsigned>(after - before);
            }
        }

        logger(INFO, "SPH setup | Fluid particles: % | Ghost particles: % | Total particles: %",
            nFluid_, nGhostBottom_ + nGhostTop_, nFluid_ + nGhostBottom_ + nGhostTop_);
        logger(INFO, "SPH setup | Bottom ghosts: % | Top ghosts: %", nGhostBottom_, nGhostTop_);

        //This is perioidc bounadry conditions. use only when the system need perodic bounadry consitions.
        // This is also used to implemnnet infinite domain.
        // ---------------- Periodic boundaries in x and y ----------------
        {
            SPHPeriodicBoundary pb;
            pb.set(Vec3D(1,0,0), getXMin(), getXMax());
            boundaryHandler.copyAndAddObject(pb);

            pb.set(Vec3D(0,1,0), getYMin(), getYMax());
            boundaryHandler.copyAndAddObject(pb);
        }
    }
        
    void actionsBeforeTimeStep() override
    {
        //Use areParticlesRemoved for particle removal or periodic bookkeeping as documented below. 
        //In some systems we need to remove the particles.
        //If SPHPeriodicBounadry is used, this option will always be used with argument 1.
        // For other cases a suitable argument may be used.
        Mercury3DSPH::areParticlesRemoved(1);

        //This is an example of how to set dynamic bounadry consitions.
        if(getNumberOfTimeSteps()<1001)
        {
            for(std::size_t iter {}; iter < particleHandler.getNumberOfObjects(); ++iter)
            {
                auto particle = static_cast<SPHParticle*>(particleHandler.getObject(iter));
                
                if(particle->getPosition().Z >= height_ - 1e-12 && particle->isGhost())
                {
                    particle->setVelocity(Vec3D(topPlateVelocity_ * getNumberOfTimeSteps() / 1000.0, 0.0, 0.0));
                }
            }
        }
    }

     //Use computeOneTimeStep only when adaptive time step is required.
    // void computeOneTimeStep() override 
    // {
    //     Mdouble dt0 = Mercury3DSPH::computeSPHTimeStep(std::min(ghostParticleRadius_, SPHParticleRadius_) * smoothingRatio_, 
    //                                                     dynamic_cast<SPHSpecies*>(speciesHandler.getObject(0)));
    //     setTimeStep(dt0);
    //     DPMBase::computeOneTimeStep();
    // }

    /**
     * @brief Sets the equation-of-state parameters used by the SPH species.
     * @param equilibriumDensity Reference density of the fluid.
     * @param densityRatioExponent Exponent used in the weakly compressible equation of state.
     */
    void setEquationOfStateParameters(Mdouble equilibriumDensity, Mdouble densityRatioExponent)
    {
        fluidEqDensity_ = equilibriumDensity;
        fluidDensityRatioExponent_ = densityRatioExponent;
    }

    /**
     * @brief Sets the constitutive-law parameters for the Bingham fluid.
     * @param viscosity Dynamic viscosity.
     * @param speedOfSound Artificial speed of sound used by the SPH formulation.
     * @param yieldStress Yield stress of the viscoplastic material.
     */
    void setConstitutiveLawParameters(Mdouble viscosity, Mdouble speedOfSound, Mdouble yieldStress)
    {
        fluidViscosity_ = viscosity;
        fluidSpeedOfSound_ = speedOfSound;
        fluidYieldStress_ = yieldStress;
    }

    /**
     * @brief Sets particle size and smoothing-length parameters.
     * @param sphParticleRadius Radius of the material SPH particles.
     * @param ghostParticleRadius Radius of the stationary ghost particles.
     * @param smoothingRatio Ratio used to derive the smoothing length from the particle radii.
     */
    void setParticleParameters(Mdouble sphParticleRadius, Mdouble ghostParticleRadius, Mdouble smoothingRatio)
    {
        SPHParticleRadius_ = sphParticleRadius;
        ghostParticleRadius_ = ghostParticleRadius;
        smoothingRatio_ = smoothingRatio;
    }

    // -fluidViscosity <Pa s> and -fluidYieldStress <Pa> set the material.
    // -regularisationTechnique 0 <eps> selects Bercovier–Engelman.
    // -regularisationTechnique 1 <m> selects Papanastasiou.
    // -densityUpdateMode <mode> <steps> [deltaIterations]
    // Modes 0/1/2/3 select summation/Shepard/continuity/continuity plus delta.
    // Supply deltaIterations only for mode 3. This driver also accepts
    // inherited arguments such as -tmax <seconds>.
    bool readNextArgument(int& i, int argc, char* argv[]) override
    {
        const std::string option(argv[i]);
        auto number = [&](int offset) -> Mdouble {
            if (offset >= argc - i) throw std::invalid_argument("Missing value for " + option);
            char* end = nullptr;
            const char* start = argv[i + offset];
            const double value = std::strtod(start, &end);
            if (end == start || *end != '\0' || !std::isfinite(value))
                throw std::invalid_argument("Invalid value for " + option);
            return value;
        };
        auto integer = [&](int offset) -> int {
            const auto value = number(offset);
            if (std::trunc(value) != value || value < std::numeric_limits<int>::min() ||
                value > std::numeric_limits<int>::max())
                throw std::invalid_argument("Expected integer for " + option);
            return static_cast<int>(value);
        };
        if (option == "-fluidViscosity") fluidViscosity_ = number(1);
        else if (option == "-fluidYieldStress") fluidYieldStress_ = number(1);
        else if (option == "-fluidEqDensity") fluidEqDensity_ = number(1);
        else if (option == "-fluidSpeedOfSound") fluidSpeedOfSound_ = number(1);
        else if (option == "-fluidDensityRatioExponent") fluidDensityRatioExponent_ = number(1);
        else if (option == "-SPHParticleRadius") SPHParticleRadius_ = number(1);
        else if (option == "-ghostParticleRadius") ghostParticleRadius_ = number(1);
        else if (option == "-smoothingRatio") smoothingRatio_ = number(1);
        else if (option == "-outputInterval") outputInterval_ = number(1);
        else if (option == "-regularisationTechnique")
        {
            const int mode = integer(1);
            if (mode == 0) regularisationTechnique_ = SPHNormalSpecies::RegularisationTechnique::BercovierEngelman;
            else if (mode == 1) regularisationTechnique_ = SPHNormalSpecies::RegularisationTechnique::Papanastasiou;
            else throw std::invalid_argument("Invalid regularisation mode");
            regularisationParameter_ = number(2);
            ++i;
        }
        else if (option == "-densityUpdateMode")
        {
            const int mode = integer(1);
            steps_ = integer(2);
            switch (mode)
            {
                case 0: densityUpdateMode_ = DensityParameters::StepMode::DENSITY_SUMMATION; break;
                case 1: densityUpdateMode_ = DensityParameters::StepMode::SHEPARD_CORRECTION; break;
                case 2: densityUpdateMode_ = DensityParameters::StepMode::CONTINUITY_ONLY; break;
                case 3:
                {
                    densityUpdateMode_ = DensityParameters::StepMode::CONTINUITY_PLUS_DELTA;
                    const int iterations = integer(3);
                    if (iterations <= 0) throw std::invalid_argument("Invalid delta iterations");
                    deltaSPHIterations_ = static_cast<std::size_t>(iterations);
                    ++i;
                    break;
                }
                default: throw std::invalid_argument("Invalid density mode");
            }
            ++i;
        }
        else return Mercury3DSPH::readNextArgument(i, argc, argv);
        // Preserve the original driver's argument-index convention: the caller
        // consumes the option and first value; this override counts extra values.
        return true;
    }

private:
    /// Returns the smoothing length used by the mixed material and ghost-particle support.
    Mdouble getSmoothingLength() const
    {
        return 0.5 * (SPHParticleRadius_ + ghostParticleRadius_) * smoothingRatio_;
    }
    Mdouble outputInterval_{0.1};

    // geometry
    const Mdouble width_{0.08};   // 8 cm -> width of plates with periodic BC
    const Mdouble length_{0.12};  // 12 cm -> length of plates with periodic BC
    const Mdouble height_{0.10};  // 10 cm -> distance between plates
    const Mdouble topPlateVelocity_{0.010}; // top plate velocity in X -direction (m/s)
    
    // SPH species variables
    // equation of state parameters
    Mdouble fluidEqDensity_{};
    Mdouble fluidDensityRatioExponent_{};

    // constitutive law parameters
    Mdouble fluidViscosity_{};    
    Mdouble fluidSpeedOfSound_{};
    Mdouble fluidYieldStress_{};
    Mdouble regularisationParameter_{20.0};
    SPHNormalSpecies::RegularisationTechnique regularisationTechnique_{SPHNormalSpecies::RegularisationTechnique::Papanastasiou};

    //Density update method
    DensityParameters::StepMode densityUpdateMode_{DensityParameters::StepMode::CONTINUITY_PLUS_DELTA};
    std::size_t deltaSPHIterations_{1};
    int steps_{0};
  
    // SPH particles variables
    Mdouble ghostParticleRadius_{};
    Mdouble SPHParticleRadius_{};
    Mdouble smoothingRatio_{};

    // --- Counting variables ---
    std::size_t nFluid_{};
    std::size_t nGhostBottom_{};
    std::size_t nGhostTop_{};

};

int main(int argc, char *argv[])
{
    //The values mention below are indicative and dummy values. Update the values given by user/human.
    // --------------------- Constitutive law parameters --------------------------------------------
    constexpr Mdouble fluidViscosity {50.0};
    constexpr Mdouble fluidSpeedOfSound {4.0};
    constexpr Mdouble fluidYieldStress {0.0};

    // --------------------- Equation of state parameters -------------------------------------------
    constexpr Mdouble fluidEqDensity {1000.0};
    constexpr Mdouble fluidDensityRatioExponent {7.0};

    // --------------------- Particle parameters ----------------------------------------------------
    constexpr Mdouble sphParticleRadius {0.005};
    constexpr Mdouble ghostParticleRadius {0.005};
    constexpr Mdouble smoothingRatio {1.2};

    MySPHCase problem;
    problem.setEquationOfStateParameters(fluidEqDensity, fluidDensityRatioExponent);
    problem.setConstitutiveLawParameters(fluidViscosity, fluidSpeedOfSound, fluidYieldStress);
    problem.setParticleParameters(sphParticleRadius, ghostParticleRadius, smoothingRatio);

    problem.setName("MySPHCase");
    problem.setTimeMax(0.3);
    //set the gravity
    problem.setGravity(Vec3D(0.0, 0.0, 0.0));

    // Use a separate run directory to preserve previous output.
    // Do not delete previous results automatically. Use a fresh run directory.
    problem.readArguments(argc, argv);

    // Thread count applies to OpenMP builds. ONE_FILE enables a combined
    // data, restart, fstat, or energy stream. NO_FILE disables that stream.
    // Particle VTK is useful for velocity, density, pressure, and wall flags.
    problem.setNumberOfOMPThreads(5);
    problem.dataFile.setFileType(FileType::ONE_FILE);
    problem.restartFile.setFileType(FileType::NO_FILE);
    problem.fStatFile.setFileType(FileType::NO_FILE);
    problem.eneFile.setFileType(FileType::NO_FILE);
    problem.setParticlesWriteVTK(true);

    logger(INFO, "Starting SPH driver: MySPHCase");
    problem.solve();

    return 0;
}
```


## Pre-compilation checklist and handoff

- Confirm class name, filename and executable target agree; initialise every required member before use.
- Check physical units, particle counts, represented volumes, density initialisation and boundary coverage. Do not reuse the original Couette mass correction factor without justification.
- Confirm domain covers expected motion, free surfaces have no unintended ghost plates, and periodic boundaries are physically required. Verify ghost-layer coverage for the selected kernel and geometry.
- Check CLI parsing against the actual inherited argument-index convention; reject invalid inputs. Verify output cadence, including physical-time output requirements for adaptive stepping (a fixed save count does not guarantee a fixed physical interval).
- Confirm no unrelated source or build files changed. Report unverified APIs and defaults rather than claiming success.
- Simulation agent: compile in the configured build directory, use a fresh run directory, inspect the initial particle configuration (including a ParaView screenshot when requested), and obtain human approval before the full run when required.
- During execution, monitor finite density, pressure and velocity, domain escape and mass balance using deterministic checks. Report anomalies to the supervisor; do not silently change physical inputs to obtain stability.
- Validation agent: compare the requested observable against the supplied experimental or analytical reference; record units, case identifiers and discrepancies.

Return the driver path, summary of changes, actual supported CLI options with defaults and units, required missing inputs, assumptions, and compilation/validation status. Do not mark unperformed checks as passed.
