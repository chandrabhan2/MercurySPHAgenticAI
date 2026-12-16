# MercurySPHAgenticAI

MercurySPHAgenticAI is a general-purpose multi-agent framework for setting up numerical simulations from plain-language instructions and research papers. Researchers and engineers can adapt the same workflow to other simulation frameworks by replacing the simulator-specific driver templates, prompts, and tools for building, running, and visualizing simulations.

**The main design goal is low memory use.** The architecture is designed to let the agents and Ollama run locally on small systems with limited VRAM. Specialized agents work in sequence, each with a configurable model context window. 
## MercurySPH example

The current implementation uses MercurySPH for smoothed particle hydrodynamics (SPH). It produces a C++ driver that defines and runs the simulation.

The included example uses a concrete slump cone test. The agents extract cone dimensions and concrete properties from the paper, then search the MercuryDPM source tree for a driver to adapt. If they find no suitable driver, they create one. They compile the driver, attempt to repair build or runtime errors, and use ParaView to render three views of the particles.

[DriverGraph.ipynb](agents/DriverGraph.ipynb) coordinates the agents with LangGraph and runs language models locally through Ollama.

**The default run is a one-step smoke test.** It checks whether the driver compiles and starts. The resulting images show the initial particle configuration. A full slump simulation, time history and comparison with experimental measurements require further work.

> [!WARNING]
> The agents can edit MercuryDPM source files and execute generated C++ code. Use an isolated working copy. Every call to `compileSimulation()` deletes and recreates the entire configured `buildDir`, including previous simulation results and images. Keep anything you need outside that directory.

## Setup

The development environment uses Linux and Python 3.12. Install the following external tools and make their commands available on your `PATH`.

| Component | Purpose |
| --- | --- |
| MercuryDPM checkout with SPH support | Provides the source tree and build targets under `Drivers/SPH` |
| C++ compiler, CMake and Make | Configure MercuryDPM and build the selected driver |
| ripgrep (`rg`) | Search the MercuryDPM source tree |
| Ollama | Serve local models for planning, PDF extraction and tool calls |
| ParaView with `pvpython` | Render VTU files offscreen using ParaView's own Python interpreter |

From the repository root, create a Python environment and install the notebook dependencies.

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install jupyterlab ipykernel python-dotenv pymupdf matplotlib \
  langchain langchain-ollama langgraph langgraph-checkpoint-sqlite langsmith "pydantic>=2"
command -v cmake make rg ollama pvpython
ollama list
```

Start the Ollama service with `ollama serve` if it is not already running. Check that the selected models are installed. PDF extraction needs a model that accepts images. Driver and file operations need tool calling, and the planning and extraction steps use structured output.

## Configure the example

Update the machine-specific paths **before importing the agents**. The driver modules initialize their file tools at import time.

| Location | Setting |
| --- | --- |
| [CreateDriverAgent.py](agents/CreateDriverAgent.py) and [ModifyDriverAgent.py](agents/ModifyDriverAgent.py) | Set both `projectDir` values to the same MercuryDPM source root. |
| [DriverGraph.ipynb](agents/DriverGraph.ipynb) | Set `projectDir` to that root, `buildDir` to its disposable `build` directory and `runDir` to `buildDir / "Drivers/SPH"`. CMake uses the parent of `buildDir` as its source directory. |
| Notebook inputs | Set `literaturePath` to a list containing the paper's PDF path. Edit `humanMsg` and set `model1`, `model2` and `model3` to names from `ollama list`. |
| Notebook environment | Update the path passed to `load_dotenv()` if using a local `.env` file. LangSmith tracing is optional. |

Start with one PDF. The current [extraction schema](agents/LiteratureAgent.py) describes slump cone geometry, material properties and measured slump values. For a different experiment, review that schema and the [driver layout](agents/driverLayout.md).

## Run the graph

Launch Jupyter from the repository root so the kernel can import `agents` and `tools`.

```bash
PYTHONPATH="$PWD${PYTHONPATH:+:$PYTHONPATH}" python -m jupyterlab agents/DriverGraph.ipynb
```

1. Select the virtual environment's kernel. Run the imports, configuration, state, node definitions and graph construction cells. The diagram cell is optional.
2. **Skip the cell starting with `step3Config` on a fresh run.** It resumes a particular saved checkpoint.
3. In the cell starting with `metrics = AgentMetric()`, choose a new `thread_id` in `writeConfig` for each independent run. Execute that cell to start the graph.
4. Inspect the result and display the images and timing dashboard in a new cell.

```python
from IPython.display import Image, display

print(result.get("imagesGenerated"))
for path in result.get("imagePaths") or []:
    display(Image(filename=str(path), width=480))

metrics.plot()
```

### Execution flow

```mermaid
flowchart TD
    Plan[Plan request] --> Paper[Extract paper data] --> Search[Search for a driver]
    Search -->|FOUND| Modify[Modify driver]
    Search -->|Other status| Create[Create driver]
    Modify --> Build[Compile driver]
    Create --> Build
    Build -->|Success| Run[Run one step]
    Build -->|Failure| Repair[Repair driver]
    Run -->|Failure| Repair
    Repair --> Build
    Run -->|Success| Render[Render XY, YZ and ZX views]
```

Compilation and runtime failures share a limit of five repair attempts. A rendering failure ends the graph with error details in `imagesGenerated`. It does not trigger a driver repair.

## Outputs and checkpoints

| Output | Location or access |
| --- | --- |
| Extracted paper | `extractedPaper/<PDF stem>/validation.md` under the kernel's working directory. Existing summaries are reused. |
| Generated or modified driver | `result["driverPath"]` |
| Selected particle frame | `result["vtuPath"]` under `runDir`. The graph selects the highest numbered frame in the identified series written during this run. |
| Particle views | `result["imagePaths"]` contains the 1200 × 1200 PNGs beside the VTU file, ending in `_XY.png`, `_YZ.png` and `_ZX.png`. |
| Performance | [AgentMetric.py](agents/AgentMetric.py) plots per-agent times, LLM inference, compilation, simulation, recovery, repair count and elapsed time. Agent and model times overlap. |
| Checkpoint history | `driverGraph-checkpoints.sqlite` in the kernel's working directory |

To resume a run, use the notebook's history cell with the original thread ID. Copy the desired snapshot's configuration into `step3Config` and run the resume cell. Checkpoints store graph state, including paths. They do not back up the build directory.

### Render an existing VTU without rebuilding

Run this from a Python environment that can import the repository's [Mercury tools](tools/MercuryToolList.py). Replace the example path with an existing particle file.

```python
from tools.MercuryToolList import generateSimulationImages

ok, message = generateSimulationImages("/path/to/SlumpConeSPHParticle_1.vtu")
print(ok, message)
```

The wrapper launches [GenerateImages.py](agents/GenerateImages.py) with `pvpython` and checks all three PNGs. If the graph cannot select a frame, check that the driver writes particle VTK output matching `*Particle_*.vtu` in `runDir`. You can also pass a specific frame to the wrapper above.

## License

[BSD 3-Clause](LICENSE)
