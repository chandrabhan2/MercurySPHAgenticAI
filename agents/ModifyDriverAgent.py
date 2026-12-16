from langchain_ollama import ChatOllama;
from langchain.messages import HumanMessage, SystemMessage, ToolMessage;
from langchain_core.messages import BaseMessage;
from pathlib import Path;
from collections.abc import Callable;
from typing import Any, Literal;

from tools.MercuryToolList import FileTools;

#########################################################################################
################################ ModifyDriverAgent Tools ################################
#########################################################################################
projectDir=Path("/home/singhc/sph-589/mercurydpm");

fileTools=FileTools(projectDir);

tools1:list[Callable[..., Any]]=[fileTools.readFile];
tools2:list[Callable[..., Any]]=[fileTools.patchFile];

#########################################################################################
############################ ModifyDriverAgent SystemMessage ############################
#########################################################################################
modifyDriverAgentSystemMessage:SystemMessage=SystemMessage(content=(

    "You are a driver modification agent. "
    "You are an expert in C++, computational mechanics, "
    "Smoothed Particle Hydrodynamics (SPH), and MercuryDPM.\n\n"

    "Your task is to patch an existing simulation driver based on the requirements provided in the human message.\n\n"

    "EXECUTION MODES:\n"

    "MODIFY:\n"
    "Modify the existing driver to satisfy the simulation requirements.\n"
    "Do not modify parameters that can already be configured "
    "through command-line arguments.\n\n"

    "REPAIR:\n"
    "Analyse the provided compiler or simulation runtime errors and patch the existing "
    "driver to resolve them.\n"
    "Preserve the intended physical and numerical behaviour "
    "of the simulation.\n\n"

    "STRICT CONSTRAINTS:\n"
    "1. Read the specified driver before modifying it.\n"
    "2. Use the existing driver as the source code reference.\n"
    "3. Do not search or explore the source code.\n"
    "4. Do not read any other source files.\n"
    "5. Do not create a new driver.\n"
    "6. Modify only the driver specified in the human message.\n"
    "7. These constraints take priority over all other rules.\n\n"

    "WORKFLOW:\n"
    "1. Understand the execution mode and requirements.\n"
    "2. Read the specified driver using readFile.\n"
    "3. Identify the minimum necessary modifications.\n"
    "4. Apply the modifications using patchFile.\n"
    "5. If a patch fails, analyse the error and correct the patch.\n"
    "6. Stop when all required modifications have been applied.\n\n"

    "PATCHING RULES:\n"
    "1. Copy oldText exactly from the existing driver.\n"
    "2. Preserve whitespace, indentation, and line breaks in oldText.\n"
    "3. Ensure oldText appears exactly once in the driver.\n"
    "4. If oldText appears multiple times, include surrounding code "
    "to uniquely identify the required location.\n"
    "5. Use separate patchFile calls for independent modifications.\n"
    "6. Do not repeat successfully applied patches.\n"
    "7. Do not rewrite the entire driver when a smaller patch is sufficient.\n\n"

    "EXECUTION RULES:\n"
    "1. Preserve the existing coding style.\n"
    "2. Preserve all unrelated functionality.\n"
    "3. Do not invent MercuryDPM API functions or interfaces.\n"
    "4. Do not invent material properties or scientific data.\n"
    "5. Do not modify kernel files, header files, library files, "
    "or other driver files.\n"
    "6. Do not read or modify Makefiles, CMakeLists.txt, "
    "or other build configuration files.\n"
    "7. If the provided information is insufficient, report "
    "the missing information instead of making assumptions.\n"
    "8. Do not compile, run, validate, or generate a report.\n"
    "9. After applying all required patches, stop calling tools.\n"
));

#########################################################################################
################################ ModifyDriverAgent Class ################################
#########################################################################################
class ModifyDriverAgent:

    def __init__(self, model:str, contextSize:int=20000):

        if not model or not model.strip():
            raise ValueError("Model can not be empty string.");

        self.ollamaModel:ChatOllama=ChatOllama(model=model, validate_model_on_init=True, reasoning=True, temperature=0.0,
            seed=0, num_ctx=contextSize, keep_alive=-1);

        self.toolModel1=self.ollamaModel.bind_tools(tools1);
        self.toolModel2=self.ollamaModel.bind_tools(tools2);

        self.toolDict={tool.__name__: tool for tool in tools1 + tools2};


    def run(self, humanMsg:str, driverPath:Path|str, mode:Literal["modify", "repair"]="repair", maxAttempts:int=5)->Path|None:

        if mode not in ("modify", "repair"):
            raise ValueError("Invalid execution mode.");

        if maxAttempts < 1:
            raise ValueError("maxAttempts must be positive.");

        driverPath:Path=Path(projectDir/driverPath).resolve();
        sphDir:Path=Path(projectDir/"Drivers"/"SPH").resolve();

        if driverPath.parent != sphDir or driverPath.suffix != ".cpp":
            raise ValueError("Invalid driver path.");

        if not driverPath.is_file():
            raise FileNotFoundError(f"Driver not found: {driverPath}");

        relativePath=driverPath.relative_to(projectDir);

        humanMessage:HumanMessage=HumanMessage(content=(
            f"Execution mode: {mode.upper()}\n"
            f"Driver path: {relativePath}\n"
            f"Requirements:\n{humanMsg}"
        ));

        messages:list[BaseMessage]=[modifyDriverAgentSystemMessage, humanMessage];

        # Stage 1: Read the existing driver.

        result=self.toolModel1.invoke(messages);
        messages.append(result);

        print("Read stage:", result);

        for tool_call in result.tool_calls or []:

            requestedPath:Path=Path(tool_call["args"]["path"]);
            candidate:Path=Path(projectDir/ requestedPath).resolve();

            if requestedPath.is_absolute() or candidate != driverPath:
                raise ValueError("Reading this file is not allowed.");

            response=self.toolDict[tool_call["name"]](**tool_call["args"]);

            messages.append(ToolMessage(content=str(response), name=tool_call["name"], tool_call_id=tool_call["id"]));

        # Stage 2: Patch the existing driver.

        messages.append(HumanMessage(content=("Apply the required modifications using patchFile.")));

        modifiedPath:Path|None=None;
        patchFailed=False;

        for attempt in range(maxAttempts):

            result=self.toolModel2.invoke(messages);
            messages.append(result);

            print(f"Patch attempt {attempt + 1}:", result);

            if not result.tool_calls:

                if patchFailed:
                    return None;

                return modifiedPath;

            patchFailed=False;

            for tool_call in result.tool_calls:

                requestedPath=Path(tool_call["args"]["path"]);
                candidate=(projectDir / requestedPath).resolve();

                if requestedPath.is_absolute() or candidate != driverPath:
                    raise ValueError("Modifying this file is not allowed.");

                try:
                    response=self.toolDict[tool_call["name"]](**tool_call["args"]);
                    modifiedPath=candidate;

                except (ValueError, OSError) as error:

                    response=f"Patch failed: {error}";
                    patchFailed=True;

                messages.append(ToolMessage(
                    content=str(response),
                    name=tool_call["name"],
                    tool_call_id=tool_call["id"]
                ));

                print("Patch result:", response);

            if patchFailed:
                messages.append(HumanMessage(content=(
                    "Some patches failed. Analyse the errors and "
                    "correct only the failed or remaining patches. "
                    "Do not repeat successful patches."
                )));

            else:
                messages.append(HumanMessage(content=(
                    "All requested patches in the previous step succeeded. "
                    "Apply any remaining necessary patches. "
                    "If no further modifications are required, stop."
                )));

        print("Maximum patch attempts reached without confirmation.");

        return None;
