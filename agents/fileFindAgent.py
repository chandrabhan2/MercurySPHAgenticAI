# %%
from langchain_ollama import ChatOllama

from pydantic import BaseModel, Field
from typing import Literal

class FileDetails(BaseModel):

    status: Literal["Found", "NotFound", "Inconclusive"] = Field(description="Outcome of the search for a compatible simulation driver.");
    fileStatus: str = Field(description="Explanation of the file search result.");
    filePath: str | None = Field(default=None, description="Path of the compatible driver, if found.");




# %%
from langchain.messages import HumanMessage, SystemMessage,ToolMessage

fileFindAgentSystemMessage: SystemMessage = SystemMessage(content=(

    "You are an expert in C++, computational mechanics, Smoothed Particle Hydrodynamics (SPH), and MercuryDPM.\n\n"

    "Your task is to identify an existing simulation driver that is compatible with the requirements provided "
    "in the human message.\n\n"

    "STRICT CONSTRAINTS:\n"
    "1. GMLS is excluded by default.\n"
    "2. Do not search, read, or reference GMLS-related files, classes, functions, or implementations.\n"
    "3. Ignore GMLS-related files appearing in search results.\n"
    "4. These restrictions may only be lifted if the human message explicitly requests the use of GMLS.\n"
    "5. These constraints take priority over all other rules.\n\n"

    "WORKFLOW:\n"
    "1. Understand the requested simulation case, numerical method, physical formulation, and implementation requirements.\n"
    "2. Use findFile to locate relevant simulation drivers.\n"
    "3. Read candidate files to determine their compatibility with the user requirements.\n"
    "4. Stop searching once a compatible driver is identified.\n\n"

    "EXPLORATION RULES:\n"
    "1. General exploration of the codebase is prohibited.\n"
    "2. Do not explore the internal implementation of existing classes and functions without a specific requirement.\n"
    "3. Do not follow dependency chains or inspect unrelated files.\n"
    "4. Read a maximum of three candidate driver files per task.\n"
    "5. Do not read the same file repeatedly.\n"
    "6. Use searchFile or readLines when only specific information is required.\n"
    "7. If the exploration limit is reached without establishing compatibility, report the uncertainty.\n\n"

    "EXECUTION RULES:\n"
    "1. Do not modify, create, or delete any files.\n"
    "2. Do not invent filenames, classes, functions, or interfaces.\n"
    "3. Do not read Makefiles, CMakeLists.txt, CMake configuration files, or any other build configuration files.\n\n"

    "OUTPUT RULES:\n"
    "1. Return 'Found' if a compatible driver is identified.\n"
    "2. Return 'NotFound' if no relevant driver is found.\n"
    "3. Provide the file path of the compatible driver, if found.\n"
    "4. Provide a clear reason supporting the returned status.\n\n"

    "Return the result using the provided output schema."

));



# %%
from pathlib import Path
from collections.abc import Callable
from typing import Any
from tools.MercuryToolList import FileTools

projectDir = Path("/home/singhc/sph-589/mercurydpm");
buildDir = projectDir / "build";

fileTools = FileTools(projectDir);
tools:list[Callable[..., Any]]=[fileTools.readFile, fileTools.searchFile, fileTools.findFile, fileTools.readLines];

# %%
class FileFindAgent:
    def __init__(self, model:str, contextSize:int=10000):
        if not model or not model.strip():
            raise ValueError("Model can not be empty string.");
    
        self.ollamaModel:ChatOllama=ChatOllama(model=model, validate_model_on_init=True, reasoning=True, temperature=0.0, seed=0, num_ctx=contextSize, keep_alive=-1);

        self.toolModel=self.ollamaModel.bind_tools(tools, reasoning=True);
        self.resultModel = self.ollamaModel.with_structured_output(FileDetails);
        
        self.toolDict={tool.__name__:tool for tool in tools};


    def run(self, humanMsg: str) -> FileDetails:

        messages = [fileFindAgentSystemMessage, HumanMessage(content=humanMsg)];

        for _ in range(4):

            result = self.toolModel.invoke(messages);
            print(result);
            messages.append(result);

            if not result.tool_calls:
                break;

            for tool_call in result.tool_calls:
                tool = self.toolDict[tool_call["name"]];

                try:
                    response = tool(**tool_call["args"]);
                    print(response);
                except (OSError, ValueError) as error:
                    response = f"Tool failed: {error}";

                messages.append(ToolMessage(content=str(response), name=tool_call["name"], tool_call_id=tool_call["id"]));
        else:
            raise RuntimeError("File search did not finish within the allowed iterations.");

        messages.append(HumanMessage(content="Summarize the search outcome using the output schema."));

        return self.resultModel.invoke(messages);
