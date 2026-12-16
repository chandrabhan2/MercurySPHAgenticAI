# MercurySPH driver development Layout

Use this guide to write a C++ case under `Drivers/SPH/`.

## Purpose

1. This document provides the technical reference for creating new MercurySPH driver files.
2. It describes the driver structure, supported APIs, parameter configuration, solver settings and implementation patterns.
3. Adapt the reference implementation according to the assigned simulation requirements.
4. All APIs documented in this file are verified against the current MercurySPH codebase and can be used without further verification.

## Required driver structure

1. License and required headers.
2. Class derived from `Mercury3DSPH`.
3. `setupInitialConditions()`: define inputs; define geometry and domain; configure solver and density schedule; register species; calculate time step; generate particles and boundaries; report initial configuration.
4. Time-step callbacks only when required by the case.
5. Public setters and `readNextArgument()`.
6. Private helpers and member variables grouped by geometry, physical inputs, numerical inputs and internal state.
7. `main()`: initialise defaults, parse arguments, configure outputs, and solve.

## Standard user-facing parameter contract

Use the following command-line argument names consistently across newly generated drivers.

Implement only the parameters applicable to the assigned simulation.

Physical parameters must be obtained from the assigned task. Do not invent missing physical or experimental parameters. Numerical defaults may be used unless the assigned task specifies otherwise.

### Physical parameters

| Argument | Meaning / unit | Default | Validation / applicability |
| --- | --- | --- | --- |
| `-fluidEqDensity` | Reference density, kg/m³ | 1000 | > 0 |
| `-fluidViscosity` | Dynamic or plastic viscosity, Pa·s | Required | >= 0
| `-fluidYieldStress` | Yield stress, Pa | Required for yield-stress fluids | >= 0;  |
| `-gravity <gx> <gy> <gz>` | Gravity components, m/s² | 0.0 0.0 -9.81 | Adapt to the physical requirements of the case |

### Numerical parameters

| Argument | Meaning / unit | Default | Validation / applicability |
| --- | --- | --- | --- |
| `-fluidSpeedOfSound` | Numerical speed of sound, m/s | 10.0 | > 0; adapt to expected flow velocity and compressibility requirements |
| `-SPHParticleRadius` | Fluid particle radius, m | 0.005 | > 0; adapt to geometry and required resolution |
| `-ghostParticleRadius` | Ghost particle radius, m | 0.005 | > 0; ghost boundaries only |
| `-smoothingRatio` | Smoothing length divided by particle radius | 1.2 | > 0; defined as h / radius, not h / spacing |
| `-densityUpdateMode <mode> <steps> [deltaIterations]` | Density update method | 3 0 1 | See mapping below |
| `-deltaCoefficient` | Density diffusion coefficient | 0.1 | >= 0; delta-SPH only |

### Simulation control parameters

| Argument | Meaning / unit | Default | Validation / applicability |
| --- | --- | --- | --- |
| `-tmax` | Simulation end time, s | Case-dependent | > 0 |

### Regularisation mode mapping

| Mode | Technique | Parameter |
| --- | --- | --- |
| 0 | Papanastasiou | m in seconds |

### Density update mode mapping

| Mode | Density update method |
| --- | --- |
| 0 | DENSITY_SUMMATION |
| 1 | SHEPARD_CORRECTION |
| 2 | CONTINUITY_ONLY |
| 3 | CONTINUITY_PLUS_DELTA |

For density update arguments:

- `steps` must be an integer.
- `steps <= 0` holds the selected phase indefinitely.
- `deltaIterations` is required only for mode 3 and must be a positive integer.

### Parameter implementation rules

- Use the exact command-line argument names defined in the parameter table.
- Do not invent additional command-line arguments not mentioned in the parameter table.
- Initialise documented default values before parsing command-line arguments.
- Implement command-line parsing so that values supplied during execution override default values.
- Expose only parameters used by the implemented simulation functionality.
- Artificial viscosity coefficients must affect the solution only when artificial viscosity is enabled.
- Use only documented inherited command-line syntax.

## Default policy

- Use the default solver settings defined in the standard user-facing parameter contract unless the assigned simulation requires different settings.
- Set all applicable solver choices explicitly.
- The reference implementation demonstrates how to configure the solver using the documented APIs.
- Do not copy case-specific parameter values from the reference implementation.
- Keep artificial viscosity disabled unless required by the assigned simulation.
- Report any deviations from the documented defaults and provide their justification.

## Solver setup

| API | Use in a case |
| --- | --- |
| `setXMin`, `setXMax`, `setYMin`, `setYMax`, `setZMin`, `setZMax` | Set domain bounds to cover the initial geometry, including boundary samples. |
| `setPressureVariation(PressureVariation)` | Choose `Mercury3DSPH::PressureVariation::Linear` |
| `setNoSlipAllowed(bool)` | Use `true` (default) for no slip at ghost walls or `false` to skip fluid–ghost shear. |
| `setTimeStep(computeSPHTimeStep(h, fluidSpecies))` | Estimate and apply a time step in seconds. Supply a representative smoothing length, typically the smallest in the case. 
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

| `setPapanastasiouM(m)` | Set the parameter for the chosen regularisation. Use m in seconds for Papanastasiou (default 10). |
| `setRheologyModel(model)` | Select `SPHNormalSpecies::RheologyModel::Bingham`. |
| `setArtificialViscosity(bool)` | Enable or disable artificial viscosity. Keep disabled unless required by the assigned simulation. |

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
- Place ghost particles in layers along solid boundaries. Use their velocity to prescribe wall motion.
- For a periodic direction, include `Boundaries/SPHPeriodicBoundary.h`, call `boundary.set(normal, min, max)`, and register it with `boundaryHandler.copyAndAddObject(boundary)`. 

## Reference implementation:

Save as `Drivers/SPH/MySPHCase.cpp` only when creating this example. This is a planar periodic Couette case, not a universal starter geometry. Do not copy its moving top plate, zero gravity, periodic directions or dimensions into unrelated cases. The example is a structural reference.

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

        // For a surface always use 3 ghost layers
        const int nGhostLayers = 3;
        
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
        Mercury3DSPH::sphKernel_.setKernelType(kernelType_);
        Mercury3DSPH::setPressureVariation(pressureVariation_);
        // Density phases run in order. Start with summation to seed density.
        // DENSITY_SUMMATION is the direct kernel sum.
        // SHEPARD_CORRECTION renormalises that sum.
        // CONTINUITY_ONLY evolves an already initialised density field.
        // CONTINUITY_PLUS_DELTA adds density diffusion. Pass its iteration
        // count as the third addPhase argument.
        // A duration <= 0 holds that phase indefinitely. With finite phases,
        // setCyclic(true) repeats the schedule and false holds the last phase.
        Mercury3DSPH::densityParameters_.addPhase(DensityParameters::StepMode::DENSITY_SUMMATION);
        Mercury3DSPH::densityParameters_.addPhase(densityUpdateMode_, steps_, deltaSPHIterations_);
        Mercury3DSPH::densityParameters_.setDeltaCoefficient(deltaCoefficient_);
        Mercury3DSPH::densityParameters_.setCyclic(false);
        Mercury3DPSH::setArtificalViscosity(true);

        //Note: Do not change the block. It is standard for every driver case.
        //--------------------------------------------------Block starts here----------------------------------------//
        // --------------------- SPECIES ------------------------------------------------------------
        SPHSpecies* speciesFluid_ = speciesHandler.copyAndAddObject(SPHSpecies());
        SPHSpecies* speciesGhost_ = speciesHandler.copyAndAddObject(SPHSpecies());

        // The speciesFluid will required all the parameters. Preserve this setup pattern, but adapt values and rheology to the case.
        speciesFluid_->setEquilibriumDensity(fluidEqDensity_);
        speciesFluid_->setKernel(sphKernel_);
        speciesFluid_->setViscosity(fluidViscosity_);
        speciesFluid_->setYieldStress(fluidYieldStress_);
        speciesFluid_->setSpeedOfSound(fluidSpeedOfSound_);
        speciesFluid_->setSmoothingRatio(smoothingRatio_);
        {
            speciesFluid_->setRegularisationTechnique(SPHNormalSpecies::RegularisationTechnique::Papanastasiou);
            speciesFluid_->setPapanastasiouM(regularisationParameter_);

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
        speciesGhost_->setViscosity(fluidViscosity_);
        speciesGhost_->setYieldStress(fluidYieldStress_);
        speciesGhost_->setSpeedOfSound(fluidSpeedOfSound_);
        speciesGhost_->setSmoothingRatio(smoothingRatio_);
        {
            speciesGhost_->setRegularisationTechnique(SPHNormalSpecies::RegularisationTechnique::Papanastasiou);
            speciesGhost_->setPapanastasiouM(regularisationParameter_);

            // Enable the solver switch with Mercury3DSPH::setArtificialViscosity(true).
            SPHNormalSpecies::ArtificialViscosityParameters av;
            av.alpha = 0.0;
            av.beta  = 0.0;
            av.eps   = 0.01; // Example positive value; inactive while AV is disabled.
            speciesGhost_->setArtificialViscosity(av);
        }
//--------------------------------------------------Block ends here----------------------------------------//
        //Compute the initial time step using the solver API. 
        //Strict Rule: The time step will be steup after the species 
        Mdouble dt0 = Mercury3DSPH::computeSPHTimeStep(std::min(ghostParticleRadius_, SPHParticleRadius_)* smoothingRatio_, speciesFluid_);
        setTimeStep(dt0);
        setSaveCount(std::round(outputInterval_ / dt0));

       // This the example of paericle placment. This Cartesian placement is specific to rectangular geometry.
       // Note: Your task is to place the particles as required by the problem.      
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

    //Note: Every simulation does not need to have both bottom and top ghost particles. 
    //Choose the ghost particles(boundary conditions) based on the requirement of the problem.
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

    /**
     * @brief Sets the equation-of-state parameters used by the SPH species.
     * @param equilibriumDensity Reference density of the fluid.
     * @param densityRatioExponent Exponent used in the weakly compressible equation of state.
     */
    void setEquationOfStateParameters(Mdouble equilibriumDensity)
    {
        fluidEqDensity_ = equilibriumDensity;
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

//### Command-line argument implementation

//- Preserve the complete `readNextArgument()` implementation
//  from the reference driver without modification.
//- Do not add, remove, rename or modify any argument handlers.
//- Preserve all associated member variables and their data types.
//- Initialise the standard parameters according to the documented
//  default policy before parsing command-line arguments.
//- Command-line values must override the initialised values.
    bool readNextArgument(int& i, int argc, char* argv[]) override
    {
        const std::string option(argv[i]);
        auto argument = [&](int offset) -> const char* {
            if (offset >= argc - i) throw std::invalid_argument("Missing value for " + option);
            return argv[i + offset];
        };
        auto number = [&](int offset) -> Mdouble {
            char* end = nullptr;
            const char* start = argument(offset);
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
        else if (option == "-SPHParticleRadius") SPHParticleRadius_ = number(1);
        else if (option == "-ghostParticleRadius") ghostParticleRadius_ = number(1);
        else if (option == "-smoothingRatio") smoothingRatio_ = number(1);
        else if (option == "-deltaCoefficient")
        {
            const Mdouble value = number(1);
            if (value < 0) throw std::invalid_argument("Expected nonnegative value for " + option);
            deltaCoefficient_ = value;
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
        return true;
    }

private:
    /// Returns the avergae smoothing length.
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

    // constitutive law parameters
    Mdouble fluidViscosity_{};    
    Mdouble fluidSpeedOfSound_{};
    Mdouble fluidYieldStress_{};
    Mdouble regularisationParameter_{10};
    SPHNormalSpecies::RegularisationTechnique regularisationTechnique_{SPHNormalSpecies::RegularisationTechnique::Papanastasiou};
    SPHNormalSpecies::RheologyModel rheologicalModel_{SPHNormalSpecies::RheologyModel::Bingham};
    SPHKernel::KernelType kernelType_{SPHKernel::KernelType::QuinticWendland};
    Mercury3DSPH::PressureVariation pressureVariation_{Mercury3DSPH::PressureVariation::Linear};

    //Density update method
    Mdouble deltaCoefficient_{0.1};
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
  
    // --------------------- Particle parameters ----------------------------------------------------
    constexpr Mdouble sphParticleRadius {0.005};
    constexpr Mdouble ghostParticleRadius {0.005};
    constexpr Mdouble smoothingRatio {1.2};

    MySPHCase problem; // The name of the problem and name of class should be the same.
    problem.setEquationOfStateParameters(fluidEqDensity);
    problem.setConstitutiveLawParameters(fluidViscosity, fluidSpeedOfSound, fluidYieldStress);
    problem.setParticleParameters(sphParticleRadius, ghostParticleRadius, smoothingRatio);

    problem.setName("MySPHCase"); //The name should match the name of the class 
    problem.setTimeMax(0.3);
    //set the gravity
    problem.setGravity(Vec3D(0.0, 0.0, 0.0)); 

    // Thread count applies to OpenMP builds. ONE_FILE enables a combined
    // data, restart, fstat, or energy stream. NO_FILE disables that stream.
    // Particle VTK is useful for velocity, density, pressure, and wall flags.
    problem.dataFile.setFileType(FileType::ONE_FILE);
    problem.restartFile.setFileType(FileType::NO_FILE);
    problem.fStatFile.setFileType(FileType::NO_FILE);
    problem.eneFile.setFileType(FileType::NO_FILE);
    problem.setParticlesWriteVTK(true);
    
    // Use a separate run directory to preserve previous output.
    // Do not delete previous results automatically. Use a fresh run directory.
    problem.readArguments(argc, argv);

    logger(INFO, "Starting SPH driver: MySPHCase"); // Use the class name in place of MySPHCase
    problem.solve();

    return 0;
}
```


## Checklist

- Confirm class name and filename, physical units, particle counts, represented volumes, density initialisation and boundary coverage. 
- Confirm domain covers expected motion, free surfaces have no unintended ghost plates, and periodic boundaries are physically required. Verify ghost-layer coverage for the selected kernel and geometry.
- Check CLI parsing against the actual inherited argument-index convention; reject invalid inputs. Verify output cadence.

Return the driver path.