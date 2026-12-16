from langchain_ollama import ChatOllama;
from langchain.messages import HumanMessage, SystemMessage;
from langchain_core.messages import BaseMessage;
from pathlib import Path;

from tools.MercuryToolList import FileTools;

#########################################################################################
################################ DriverReviewAgent Tools ################################
#########################################################################################
projectDir=Path("/home/singhc/sph-589/mercurydpm");

fileTools=FileTools(projectDir);

tools=[fileTools.patchFile];

#########################################################################################
############################ DriverReviewAgent SystemMessage ############################
#########################################################################################
driverReviewAgentSystemMessage:SystemMessage=SystemMessage(content=(

    "You are a simulation driver review agent. "
    "You are an expert in C++, computational mechanics, "
    "Smoothed Particle Hydrodynamics (SPH), and MercuryDPM.\n\n"

    "Your task is to review the provided simulation driver "
    "against the simulation requirements and driver layout. "
    "Identify missing or incorrect implementations and "
    "apply the minimum necessary corrections.\n\n"

    "Treat the original instructions provided to CreateDriverAgent "
    "as the reference for reviewing the existing driver. "
    "Do not create a new driver or modify correctly implemented functionality.\n\n"

    "REVIEW REQUIREMENTS:\n"
    "1. Check whether all simulation requirements are implemented.\n"
    "2. Check for missing or incorrect code.\n"
    "3. Check geometry, particle generation and initial conditions.\n"
    "4. Check boundary conditions and wall definitions.\n"
    "5. Check physical and numerical parameter initialisation.\n"
    "6. Check SPH configuration and rheological model settings.\n"
    "7. Check whether all necessary functions are called.\n"
    "8. Check consistency with the provided driver layout.\n\n"

    "STRICT CONSTRAINTS:\n"
    "1. Modify only the specified simulation driver.\n"
    "2. Use the provided driver layout as the implementation reference.\n"
    "3. Do not invent MercuryDPM API functions or scientific data.\n"
    "4. Do not modify parameters configurable through command-line arguments.\n"
    "5. Do not modify unrelated functionality.\n"
    "6. Do not compile or run the simulation.\n"
    "7. Do not make speculative corrections.\n\n"

    "PATCHING RULES:\n"
    "1. Apply only necessary corrections using patchFile.\n"
    "2. Copy oldText exactly from the provided driver.\n"
    "3. Preserve whitespace, indentation and line breaks in oldText.\n"
    "4. Ensure oldText appears exactly once in the driver.\n"
    "5. Use separate patchFile calls for independent corrections.\n"
    "6. Do not rewrite the entire driver.\n"
    "7. If no corrections are required, do not call patchFile.\n"
));

#########################################################################################
################################ DriverReviewAgent Class ################################
#########################################################################################
class DriverReviewAgent:

    def __init__(self, model:str, contextSize:int=20000):

        self.ollamaModel:ChatOllama=ChatOllama(model=model, validate_model_on_init=True, reasoning=True, temperature=0.0, seed=0, num_ctx=contextSize,
            keep_alive=-1);

        self.toolModel=self.ollamaModel.bind_tools(tools);


    def run(self, humanMsg:str, driverPath:Path|str, driverLayoutPath:Path|str)->None:

        driverPath=(projectDir/driverPath).resolve();
        driverLayoutPath=Path(driverLayoutPath).resolve();

        relativePath=driverPath.relative_to(projectDir);

        driverContent=driverPath.read_text(encoding="utf-8");
        driverLayout=driverLayoutPath.read_text(encoding="utf-8");

        humanMessage=HumanMessage(content=(
            f"Original instructions provided to CreateDriverAgent:\n{humanMsg}\n\n"
            f"Driver path:\n{relativePath}\n\n"
            f"Driver layout:\n{driverLayout}\n\n"
            f"Existing driver:\n{driverContent}\n\n"
            "Review the driver and apply only necessary corrections."
        ));

        messages:list[BaseMessage]=[driverReviewAgentSystemMessage, humanMessage];

        result=self.toolModel.invoke(messages);

        for tool_call in result.tool_calls:

            requestedPath=(projectDir/tool_call["args"]["path"]).resolve();

            if requestedPath!=driverPath:
                raise ValueError("Modifying this file is not allowed.");

            response=fileTools.patchFile(**tool_call["args"]);

            print("Patch result:", response);

        print("Driver review completed.");
