"""Find existing MercuryDPM simulation drivers using read-only file tools."""

from langchain.messages import HumanMessage, SystemMessage,ToolMessage
from langchain_core.messages import BaseMessage
from langchain_ollama import ChatOllama
from pathlib import Path
from collections.abc import Callable
from pydantic import BaseModel, Field
from typing import Literal, Any

from tools.MercuryToolList import FileTools

#########################################################################################
############################### Schema for fileFindAgent ################################
#########################################################################################
class FileDetails(BaseModel):
    """Report the search outcome, its explanation, and the optional driver path.

    The outcome is FOUND for a compatible driver, NOTFOUND when the search yields no match.
    """
    status:Literal["FOUND", "NOTFOUND"] = Field(description="Outcome of the search for a compatible simulation driver.");
    fileStatus:str = Field(description="Explanation of the file search result.");
    filePath:str|None = Field(default=None, description="Path of the compatible driver, if found.");

#########################################################################################
############################## fileFindAgent SystemMessage ##############################
#########################################################################################
fileFindAgentSystemMessage: SystemMessage = SystemMessage(content=(

    "You are an expert in C++, computational mechanics, Smoothed Particle Hydrodynamics (SPH), and MercurySPH.\n\n"

    "Your task is to identify an existing simulation driver that is compatible with the requirements provided in the human message.\n\n"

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

    "EXECUTION RULES:\n"
    "1. Do not modify, create, or delete any files.\n"
    "2. Do not invent filenames, classes, functions, or interfaces.\n"
    "3. Do not read Makefiles, CMakeLists.txt, CMake configuration files, or any other build configuration files.\n\n"

    "OUTPUT RULES:\n"
    "1. Return 'FOUND' if a compatible driver is identified.\n"
    "2. Return 'NOTFOUND' if the search establishes that no compatible driver exists.\n"
    "3. Provide the file path only when the status is 'FOUND'.\n"
    "4. Provide a clear reason supporting the returned status.\n"

    "Return the result using the provided output schema."
));

#########################################################################################
################################ FileFindAgent Class ####################################
#########################################################################################
class FileFindAgent:
    """Class to find and inspect candidate drivers under `projectDir`."""

    def __init__(self, model:str, projectDir:str|Path, contextSize:int=10000, maxFilesToRead:int=3, maxIterations:int=4):
        """Configure the Ollama model and per-request search limits.

        `contextSize` is the model context window in tokens. `maxFilesToRead`
        caps the number of distinct files successfully read, and `maxIterations`
        caps tool-selection rounds before the final summary call. Each round
        can request multiple tool calls.

        A blank model name or either search limit below one raises `ValueError`.
        """

        if isinstance(projectDir, str) and not projectDir.strip():
            raise ValueError("fileFindAgent::FileFindAgent:Project directory can not be empty.");
    
        self.projectDir = Path(projectDir).expanduser().resolve();
        fileTools=FileTools(self.projectDir);
        tools:list[Callable[..., Any]]=[fileTools.readFile, fileTools.findFile];

        if not model or not model.strip():
            raise ValueError("fileFindAgent::FileFindAgent:Model can not be empty string.");

        if maxFilesToRead<1:
            raise ValueError("fileFindAgent::FileFindAgent:Maximum files to read can not be less than 1.");

        if maxIterations<1:
            raise ValueError("fileFindAgent::FileFindAgent:Maximum number of iterations can not be less than 1.");

        self.maxFilesToRead:int=maxFilesToRead;
        self.maxIterations:int=maxIterations;
    
        self.ollamaModel:ChatOllama=ChatOllama(model=model, validate_model_on_init=True, reasoning=True, temperature=0.0, seed=0, num_ctx=contextSize, keep_alive=-1);

        self.toolModel=self.ollamaModel.bind_tools(tools);
        self.resultModel = self.ollamaModel.with_structured_output(FileDetails);
        
        self.toolDict={tool.__name__:tool for tool in tools};


    def run(self, humanMsg: str)->FileDetails:
        """Search for a driver compatible with the plain-text requirements.

        Send candidate search results, file contents, and handled tool errors
        back to the model. Once it stops calling tools or reaches the iteration
        limit, ask it to summarize the evidence as `FileDetails`.

        The final model call supplies the status, explanation, and optional path.
        Its reported path is not checked against the files read during the search.
        """
        filesRead:set[Path] = set();
        messages:list[BaseMessage]=[fileFindAgentSystemMessage, HumanMessage(content=humanMsg)];

        for _ in range(self.maxIterations):

            result = self.toolModel.invoke(messages);
            messages.append(result);

            if not result.tool_calls:
                break;

            for tool_call in result.tool_calls:
                
                toolName=tool_call["name"];
                toolArgs=tool_call["args"];
                
                try:
                    tool = self.toolDict[toolName];

                    if toolName=='readFile':
                        filePath=(self.projectDir/toolArgs["path"]).resolve();
                        
                        if filePath in filesRead:
                            raise ValueError(f"File has already been read: {filePath}");
                        
                        if len(filesRead) >= self.maxFilesToRead:
                            raise ValueError(f"Maximum file reading limit of {self.maxFilesToRead}reached.");

                        response = tool(**toolArgs);
                        filesRead.add(filePath);

                    elif toolName=="findFile":
                        response = tool(**toolArgs);
                    else:
                        raise ValueError(f"fileFindAgent::FileFindAgent:run:Unsupported tool: {toolName}");
                except (OSError, ValueError, KeyError, TypeError) as error:
                    response = f"Tool failed: {error}";
                
                messages.append(ToolMessage(content=str(response), name=toolName, tool_call_id=tool_call["id"]));

        else:
            messages.append(HumanMessage(content=("The maximum number of search iterations has been reached. Evaluate the available evidence. Return NOTFOUND if compatibility cannot be established.")));

        messages.append(HumanMessage(content="Summarize the search outcome using the output schema."));

        return self.resultModel.invoke(messages);
