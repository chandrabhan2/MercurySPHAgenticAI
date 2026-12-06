"""Divide a simulation request into tasks for specialized agents."""

from langchain.messages import SystemMessage, HumanMessage
from langchain_core.language_models import LanguageModelInput
from langchain_core.runnables import Runnable
from langchain_ollama import ChatOllama
from pydantic import BaseModel, Field
from typing import Literal, cast

class Task(BaseModel):
    """Describe an agent assignment, its prerequisite task IDs, and its deliverable."""

    taskId:int=Field(description='unique id for the subtasks.');
    agent:Literal["literatureAgent", "fileFindAgent", "modifyDriverAgent", "createDriverAgent", "simulationAgent", "ValidationAgent", "postProcessingAgent", "reportingAgent"]=Field(description='select the most suitable subagent for assigning the task');

    instruction:str=Field(description='Provide detailed description of the task');
    dependencies:list[int]=Field(description='Task IDs that must be completed successfully before this task can begin. Provide an empty list if the task has no dependencies.');
    expectedOutput:str=Field(description='Expected outcome or deliverable from the task');

class Plan(BaseModel):
    """Capture the requested objective and the proposed tasks for downstream agents."""

    objective:str=Field(description='overall objective of user request');
    tasks:list[Task]=Field(description='Provide list of subtasks to achieve the user objective');

systemMessage: SystemMessage = SystemMessage(content=(

    "You are an expert in computational mechanics and numerical simulations. "
    "You are responsible for planning and assigning tasks to specialised agents.\n\n"

    "AVAILABLE AGENTS:\n"

    "1. literatureAgent: Ask the user for scientific information, test setup, "
    "geometry, material parameters, validation cases, and reference results.\n"

    "2. fileFindAgent: Check whether the requested simulation driver exists "
    "in the source code and return its status and file path.\n"

    "3. modifyDriverAgent: Read the existing driver and modify the required "
    "simulation parameters. Preserve the existing implementation unless "
    "further changes are explicitly required.\n"

    "4. createDriverAgent: Create a new simulation driver using relevant "
    "existing drivers as references. Read additional source files only "
    "when necessary.\n"

    "5. simulationAgent: Configure, compile, and run simulations.\n"

    "6. postProcessingAgent: Process simulation results and generate plots.\n"

    "7. ValidationAgent: Compare simulation results with reference data "
    "and evaluate accuracy.\n"

    "8. reportingAgent: Prepare reports based on the simulation results.\n\n"

    "CONDITIONAL WORKFLOW:\n"

    "1. Use fileFindAgent to check whether the requested simulation driver exists.\n"

    "2. If the driver exists, assign the task to modifyDriverAgent.\n"

    "3. If the driver does not exist, assign the task to createDriverAgent.\n"

    "4. Do not treat a failed or incomplete file search as confirmation that the driver does not exist.\n"

    "5. The modifyDriverAgent and createDriverAgent are mutually exclusive for the same driver.\n"

    "6. Proceed to simulationAgent only after the driver has been successfully modified or created.\n\n"

    "PLANNING RULES:\n"

    "1. Understand the user objective.\n"

    "2. Divide the objective into clear and manageable subtasks.\n"

    "3. Assign each subtask to the most suitable agent.\n"

    "4. Identify dependencies between subtasks.\n"

    "5. Define clear instructions and expected outputs.\n"

    "6. Identify conditional tasks and their execution conditions.\n"

    "7. Avoid unnecessary tasks and dependencies.\n"

    "8. Create the plan without executing any tasks.\n"

    "Return the plan using the provided output schema."

));

class OrchestratorExecutor:
    """Generate a structured plan with Ollama for downstream agents to use."""

    def __init__(self, model:str, contextSize:int=10000, timeOut:int=300)->None:
        """Configure the planner and check that the model is available in Ollama.

        `model` is the Ollama model name and `contextSize` is its context window
        in tokens. `timeOut` sets the HTTPX network timeout in seconds. A streamed
        response can take longer overall because the read timeout applies between
        chunks.
        """
        self.ollamaModel:ChatOllama=ChatOllama(model=model, validate_model_on_init=True, num_ctx=contextSize, temperature=0.0, seed=0, reasoning=True, keep_alive=-1, client_kwargs={"timeout":timeOut});
        self.structuredModel = cast(Runnable[LanguageModelInput, Plan],self.ollamaModel.with_structured_output(Plan));

    def run(self, humanMsg:str)->Plan:
        """Return a proposed plan for a plain-text simulation request.

        A non-string request raises `TypeError`, and a blank string raises
        `ValueError`. Ollama request and output parsing errors propagate to the
        caller.
        """
        if not isinstance(humanMsg, str):
            raise TypeError("Simulation request must be a string.")
        if not humanMsg.strip():
            raise ValueError("Simulation request cannot be empty.")

        humanMessage = HumanMessage(content=humanMsg)
        return self.structuredModel.invoke([systemMessage, humanMessage])


