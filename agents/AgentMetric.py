"""Measure one DriverGraph invocation, including nested LangChain model calls.

    from agents.AgentMetric import AgentMetric

    metrics = AgentMetric()
    result = workFlow.invoke(initialState, config={**writeConfig, "callbacks": [metrics]})
    metrics.plot()

Use a fresh handler for each invocation. Timings are cumulative seconds and
overlap. Agent times include model calls. Recovery covers repair nodes only.
Compilation and simulation include all attempts, including one-step runs.
"""

from collections import defaultdict;
from threading import RLock;
from time import perf_counter;

from langchain_core.callbacks import BaseCallbackHandler;

#########################################################################################
######################### DriverGraph nodes and repair detection ########################
#########################################################################################
_AGENTS={
    "callingOrchestratorAgent": "OrchestratorAgent",
    "callingLiteratureAgent": "LiteratureAgent",
    "callingFileFindAgent": "FileFindAgent",
    "callingCreateDriver": "CreateDriverAgent",
    "callingModifyDriver": "ModifyDriverAgent",
};
_COMPILE="callingCompileSimulationStatus";
_SIMULATE="callingRunSimulation";


def _is_repair(state):
    """Match DriverGraph's repair branch, excluding its exhausted-limit guard."""
    get=state.get if isinstance(state, dict) else lambda key: getattr(state, key, None);
    if get("driverPath") is None or (get("repairAttempted") or 0) >= 5:
        return False;
    return any(status and not status[0] for status in
               (get("simulationCompiled"), get("simulationRun")));

#########################################################################################
################################### AgentMetric Class ###################################
#########################################################################################
class AgentMetric(BaseCallbackHandler):
    """Collect synchronous or asynchronous LangGraph callback events."""

    run_inline=True;

    def __init__(self):
        self._lock=RLock();
        self._root=None;
        self._nodes={};
        self._models={};
        self._agents=defaultdict(float);
        self._inference=self._compile=self._simulation=0.0;
        self._recovery=self._elapsed=0.0;
        self._attempts=0;

    def on_chain_start(self, serialized, inputs, *, run_id, parent_run_id=None, name=None, **kwargs):
        with self._lock:
            if parent_run_id is None:
                self._root=run_id;
            elif parent_run_id != self._root or name not in (*_AGENTS, _COMPILE, _SIMULATE):
                return;
            repair=name == "callingModifyDriver" and _is_repair(inputs);
            if repair:
                self._attempts+=1;
            self._nodes[run_id]=(perf_counter(), name, repair);

    def on_chain_end(self, outputs, *, run_id, **kwargs):
        with self._lock:
            node=self._nodes.pop(run_id, None);
            if node is None:
                return;
            start, name, repair=node;
            seconds=perf_counter() - start;
            if run_id == self._root:
                self._elapsed=seconds;
            elif name == _COMPILE:
                self._compile+=seconds;
            elif name == _SIMULATE:
                self._simulation+=seconds;
            else:
                self._agents[_AGENTS[name]]+=seconds;
                if repair:
                    self._recovery+=seconds;

    def on_chain_error(self, error, **kwargs):
        self.on_chain_end(None, **kwargs);

    def on_llm_start(self, serialized, prompts, *, run_id, **kwargs):
        with self._lock:
            self._models[run_id]=perf_counter();

    def on_chat_model_start(self, serialized, messages, **kwargs):
        self.on_llm_start(serialized, messages, **kwargs);

    def on_llm_end(self, response, *, run_id, **kwargs):
        """Prefer Ollama prompt and generation nanoseconds, else use call latency."""
        with self._lock:
            start=self._models.pop(run_id, None);
            if start is None:
                return;
            elapsed=perf_counter() - start;
            if response and response.generations and response.generations[0]:
                generation=response.generations[0][0];
                message=getattr(generation, "message", None);
                info=getattr(message, "response_metadata", {}) or generation.generation_info or {};
                prompt=info.get("prompt_eval_duration");
                output=info.get("eval_duration");
                if isinstance(prompt, (int, float)) and isinstance(output, (int, float)):
                    elapsed=(prompt + output) / 1e9;
            self._inference+=elapsed;

    def on_llm_error(self, error, **kwargs):
        self.on_llm_end(None, **kwargs);

    def report(self)->dict:
        """Return a JSON-compatible snapshot of completed timings and attempts started."""
        with self._lock:
            return {
                "agent_seconds": dict(self._agents),
                "llm_inference_seconds": self._inference,
                "compilation_seconds": self._compile,
                "numerical_simulation_seconds": self._simulation,
                "error_recovery_seconds": self._recovery,
                "repair_attempts": self._attempts,
                "end_to_end_seconds": self._elapsed,
            };

    def plot(self):
        """Return a Matplotlib figure for inline display in Jupyter."""
        import matplotlib.pyplot as plt;

        data=self.report();
        phases={
            "LLM inference": data["llm_inference_seconds"],
            "Compilation": data["compilation_seconds"],
            "Numerical simulation": data["numerical_simulation_seconds"],
            "Error recovery": data["error_recovery_seconds"],
        };
        fig, axes=plt.subplots(1, 2, figsize=(12, 4.6));
        fig.subplots_adjust(left=.18, right=.97, bottom=.22, top=.73, wspace=.66);
        fig.text(.035, .89, "Workflow performance", fontsize=17, weight="bold");
        fig.text(.52, .89, f"End to end   {data['end_to_end_seconds']:,.2f} s",
                 fontsize=13, weight="bold");
        fig.text(.965, .89, f"Repair attempts   {data['repair_attempts']}",
                 ha="right", fontsize=13, weight="bold");
        for ax, title, values, color in [
            (axes[0], "Execution by agent", data["agent_seconds"], "#245ba5"),
            (axes[1], "Workflow timings", phases, "#087e75"),
        ]:
            ax.set_title(title, loc="left", weight="bold", pad=12);
            bars=ax.barh(list(values), list(values.values()), height=.55, color=color);
            ax.invert_yaxis();
            ax.bar_label(bars, labels=[f"{v:,.3g} s" for v in values.values()], padding=5);
            ax.set_xlim(0, (max(values.values(), default=0) or 1) * 1.5);
            ax.spines[:].set_visible(False);
            ax.tick_params(length=0, pad=6);
            ax.xaxis.set_major_locator(plt.MaxNLocator(4));
            ax.grid(axis="x", color="#e2e8ef");
            ax.set_axisbelow(True);
            ax.set_xlabel("Seconds");
            if not values:
                ax.text(.5, .5, "No completed agents", ha="center", transform=ax.transAxes);
        fig.text(.035, .04, "Timings overlap. Agent times include model calls. "
                 "Compilation and simulation include retries.", color="#475569");
        return fig;
