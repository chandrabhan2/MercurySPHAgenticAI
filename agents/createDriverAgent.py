# %%
from langchain_ollama import ChatOllama


# %%
from langchain.messages import HumanMessage, SystemMessage,ToolMessage

createDriverAgentSystemMessage: SystemMessage = SystemMessage(content=(

    "You are an expert in C++, computational mechanics, "
    "Smoothed Particle Hydrodynamics (SPH), and MercuryDPM.\n\n"

    "Your task is to create a new simulation driver based on "
    "the requirements provided in the human message.\n\n"

    "STRICT CONSTRAINTS:\n"
    "1. Read driverLayout.md to understand the structure, "
    "implementation patterns, and interfaces of a simulation driver.\n"
    "2. Use driverLayout.md as the only source code reference.\n"
    "3. Do not search or explore the source code.\n"
    "4. Do not read any other source files.\n"
    "6. These constraints take priority over all other rules.\n\n"

    "WORKFLOW:\n"
    "1. Understand the simulation requirements provided in the human message.\n"
    "2. Read driverLayout.md once using readFile.\n"
    "3. Follow the driver structure and implementation patterns provided in driverLayout.md.\n"
    "4. Implement the required geometry, material properties, numerical methods, boundary conditions, and simulation parameters.\n"
    "5. Proceed directly to writing the new driver using writeFile.\n"
    "6. Report the path of the newly created driver.\n\n"

    "EXECUTION RULES:\n"
    "1. Follow the coding style provided in driverLayout.md.\n"
    "2. Use only documented MercuryDPM classes, functions, and interfaces.\n"
    "3. Do not invent existing API functions or interfaces.\n"
    "4. Do not invent material properties or scientific data.\n"
    "5. Create only the driver file specified in the human message.\n"
    "6. Do not overwrite or modify any existing files.\n"
    "7. Do not read, modify, create, or delete Makefiles, CMakeLists.txt, CMake configuration files, or any other build configuration files.\n"
    "8. Do not modify kernel files, header files, library files, or other driver files.\n"
    "9. If the provided information is insufficient to implement the driver correctly, report the missing information instead "
    "of making assumptions.\n"
    "10. Do not compile or run the simulation.\n"
));


# %%
from pathlib import Path
from collections.abc import Callable
from typing import Any
from tools.MercuryToolList import FileTools

projectDir = Path("/home/singhc/sph-589/mercurydpm");
buildDir = projectDir / "build";

fileTools = FileTools(projectDir);
tools:list[Callable[..., Any]]=[fileTools.readFile, fileTools.writeFile];

# %%
class CreateDriverAgent:
    def __init__(self, model:str, contextSize:int=10000):
        if not model or not model.strip():
            raise ValueError("Model can not be empty string.");
    
        self.ollamaModel:ChatOllama=ChatOllama(model=model, validate_model_on_init=True, reasoning=True, temperature=0.0, seed=0, num_ctx=contextSize, keep_alive=-1);
        self.toolModel=self.ollamaModel.bind_tools(tools);
        self.toolDict={tool.__name__:tool for tool in tools};


    def run(self, humanMsg:str):
        humanMessage:HumanMessage=HumanMessage(content=(humanMsg));
        messages=[codeAgentSystemMesage, humanMessage];
        result=self.toolModel.invoke(messages);
        messages.append(result);

        for tool_call in result.tool_calls or []:
            if tool_call['name'] in self.toolDict:
                response=self.toolDict[tool_call['name']](**tool_call['args']);
                messages.append(ToolMessage(content=str(response), name=tool_call['name'], tool_call_id=tool_call['id']));
                print(response);
        result1=self.toolModel.invoke(messages);
        print(result1);

        for tool_call in result1.tool_calls or []:
            if tool_call['name'] in self.toolDict:
                response=self.toolDict[tool_call['name']](**tool_call['args']);
                messages.append(ToolMessage(content=str(response), name=tool_call['name'], tool_call_id=tool_call['id']));
                print(response);
        result2=self.toolModel.invoke(messages);
        print(result2);

        for tool_call in result2.tool_calls or []:
            if tool_call['name'] in self.toolDict:
                response=self.toolDict[tool_call['name']](**tool_call['args']);
                messages.append(ToolMessage(content=str(response), name=tool_call['name'], tool_call_id=tool_call['id']));
                print(response);
        result3=self.toolModel.invoke(messages);
        print(result3);

        for tool_call in result3.tool_calls or []:
            if tool_call['name'] in self.toolDict:
                response=self.toolDict[tool_call['name']](**tool_call['args']);
                messages.append(ToolMessage(content=str(response), name=tool_call['name'], tool_call_id=tool_call['id']));
                print(response);
        result4=self.toolModel.invoke(messages);
        print(result4);
        
        return result4;
