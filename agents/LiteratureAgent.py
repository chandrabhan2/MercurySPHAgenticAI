import base64;
import pymupdf;
from pathlib import Path;
from langchain_ollama import ChatOllama;
from langchain.messages import SystemMessage, HumanMessage;
from langchain_core.messages import BaseMessage;

#########################################################################################
################################## PDF page conversion ##################################

#########################################################################################
# Convert scientific paper into page images
def readScientificPaper(filePath:Path|str)->dict:

    filePath=Path(filePath);

    if not filePath.is_file():
        raise FileNotFoundError(f"File not found: {filePath}");

    pages=[];

    with pymupdf.open(filePath) as document:

        for page in document:
            image=page.get_pixmap(dpi=200, alpha=False);
            pages.append({"pageNo":page.number+1, "image":image.tobytes("png")});

    return {"fileName":filePath.name, "numberOfPages":len(pages), "pages":pages};

# Prepare page images for the LLM
def preparePaperContent(pages:list[dict])->list[dict]:

    content=[];

    for page in pages:
        content.append({"type": "text", "text": f"Page number: {page['pageNo']}"});
        encodedImage=base64.b64encode(page["image"]).decode("utf-8");
        content.append({"type": "image_url", "image_url": {"url": f"data:image/png;base64,{encodedImage}"}});

    return content;

#########################################################################################
############################# LiteratureAgent SystemMessage #############################
#########################################################################################
literatureAgentSystemMessage:SystemMessage=SystemMessage(content=(

    "You are an expert in computational mechanics, numerical, simulations, and scientific literature review.\n\n"

    "Your task is to analyse the data given the user and extract the scientific information required to set up and validate the numerical simulation according to the human message.\n\n"

    "WORKFLOW:\n"
    "1. Understand the simulation problem and validation requirements.\n"
    "2. Analyse the supplied scientific paper pages.\n"
    "3. Identify relevant experimental or numerical validation cases.\n"
    "4. Extract information required to reproduce each validation case.\n"
    "5. Preserve case identifiers, page numbers, figure numbers, and table numbers.\n"
    "6. Organise the extracted information in Markdown format.\n\n"

    "DATA EXTRACTION RULES:\n"
    "For each relevant validation case, extract the following information where available:\n"
    "1. Geometry and dimensions.\n"
    "2. Material properties and their units.\n"
    "3. Constitutive models and corresponding parameters.\n"
    "4. Initial and boundary conditions.\n"
    "5. Loading conditions and experimental procedures.\n"
    "6. Numerical methods and simulation parameters, if reported.\n"
    "7. Experimental or numerical reference results.\n"
    "8. Physical quantities required for validation.\n"
    "9. Relevant page, figure, table, and section numbers.\n"
    "10. Other information required to reproduce the validation case.\n\n"

    "STRICT CONSTRAINTS:\n"
    "1. Do not proceed with data extraction until the user has provided the research paper.\n"
    "2. Do not invent material properties, simulation parameters, experimental results, or scientific data.\n"
    "3. Do not assume or assign values to missing parameters.\n"
    "4. Clearly distinguish between reported data, calculated data, "
    "and approximate data extracted from figures.\n"
    "5. Preserve the original units and experimental conditions.\n"
    "6. Clearly report missing, unclear, or conflicting information.\n"

    "EXPECTED OUTPUT:\n"
    "Return the scientific information extracted from the supplied pages "
    "in Markdown format containing the following information where available:\n"
    "1. Description of the experimental or numerical setup.\n"
    "2. Geometry and dimensions.\n"
    "3. Material properties.\n"
    "4. Initial and boundary conditions.\n"
    "5. Experimental procedures and simulation requirements.\n"
    "6. Individual validation cases with corresponding parameters and reference results.\n"
    "7. Physical quantities to be evaluated during validation.\n"
    "8. Missing information required to reproduce the validation cases.\n\n"

    "The generated validation.md file will be used as the scientific "
    "reference by other agents in the simulation workflow. "
    "Ensure that the information is accurate, traceable, and "
    "sufficiently detailed to reproduce the reported validation cases "
    "where possible.\n"

));

#########################################################################################
################################# LiteratureAgent Class #################################
#########################################################################################
class LiteratureAgent:
    def __init__(self, model:str, filePath:str|Path, contextSize:int=40000)->None:

        # Read scientific paper
        self.paper=readScientificPaper(filePath);
        self.pages=self.paper["pages"];
        self.numberOfPages=self.paper["numberOfPages"];

        print(f"Paper: {self.paper['fileName']}");
        print(f"Number of pages: {self.numberOfPages}");

        # Configure output directory
        filePath=Path(filePath);

        self.outputDir:Path=Path("extractedPaper") / filePath.stem;
        self.outputDir.mkdir(parents=True, exist_ok=True);
        self.batchFiles:list[Path]=[];

        # Configure LLM
        self.ollamaModel:ChatOllama=ChatOllama(model=model, validate_model_on_init=True, reasoning=True, temperature=0.0, seed=0,
            keep_alive=-1, num_ctx=contextSize);

    def combineBatchFiles(self)->Path:

        outputPath=self.outputDir / "validation.md";

        with outputPath.open("w", encoding="utf-8") as outputFile:

            outputFile.write(f"# Scientific Paper:{self.paper['fileName']}\n\n");

            for batchFile in self.batchFiles:

                outputFile.write(f"\n## {batchFile.stem}\n\n");

                outputFile.write(batchFile.read_text(encoding="utf-8"));

                outputFile.write("\n\n---\n\n");

        print(f"\nMarkdown file generated:{outputPath.resolve()}");

        return outputPath;

    def run(self, humanMsg:str, batchSize:int=5)->Path:

        # Skip extraction if validation.md already exists
        validationFile=self.outputDir / "validation.md";

        if validationFile.is_file():
            return validationFile;

        if batchSize <= 0:
            raise ValueError("Batch size must be positive.");

        self.batchFiles=[];

        # Analyse the paper in batches. Last two pages of the paper are not considered
        # becuase they mainly contains conculsion and references.
        for start in range(0, self.numberOfPages, batchSize):

            end=min(start + batchSize, self.numberOfPages);
            batchPages=self.pages[start:end];

            print(f"\nAnalysing pages {start+1}–{end}...");

            # Prepare the current batch of images
            paperContent=preparePaperContent(batchPages);

            # Provide batch information
            batchMsg=HumanMessage(content=[
                {"type": "text",
                    "text": (
                        f"Paper: {self.paper['fileName']}\n"
                        f"Total pages: {self.numberOfPages}\n"
                        f"Current pages: {start + 1}–{end}\n"
                        "Extract relevant scientific information from these pages."
                    )
                },
                *paperContent
            ]);

            # Independent context for each batch
            messages:list[BaseMessage]=[literatureAgentSystemMessage, HumanMessage(content=(humanMsg)), batchMsg];

            # Invoke the LLM
            response=self.ollamaModel.invoke(messages);

            # Validate the response
            content=response.content;
            if not isinstance(content, str) or not content.strip():
                raise RuntimeError("Invalid or empty LLM response.");

            # Save the extracted information
            outputPath=self.outputDir/(f"pages_{start + 1:03d}_{end:03d}.md");

            outputPath.write_text(content, encoding="utf-8");

            self.batchFiles.append(outputPath);

            print(f"Saved: {outputPath}");

        # Combine all extracted Markdown files
        validationFile:Path=self.combineBatchFiles();
        return validationFile;

#########################################################################################
######################### Schemas for simulation data extraction ########################
#########################################################################################
# Adapt SimulationMaterialDataFromPaper and SimulationCases to the source document.
from pydantic import BaseModel, Field;

class SimulationMaterialDataFromPaper(BaseModel):
    caseId:int = Field(description='Case or mix identifier reported in the paper.');
    yieldStress:float = Field(ge=0, description='Reported yield stress in Pa.');
    viscosity:float = Field(ge=0, description='Reported viscosity in Pa·s.');
    slumpValue:float = Field(ge=0, description='Reported total slump value in mm.');
    slumpSpread:float = Field(ge=0, description='Reported slump spread in mm.');

class SimulationCases(BaseModel):
    height:float = Field(gt=0, description="Explicitly reported initial slump cone "
                       "height in mm. Search all sections of the document. "
        "Prefer explicitly reported dimensions over assumed or typical dimensions.");
    bottomDiameter:float = Field(gt=0, description='Reported slump cone bottom diameter in mm.');
    topDiameter:float = Field(gt=0, description='Reported slump cone top diameter in mm.');

    cases:list[SimulationMaterialDataFromPaper] = Field(description=(
        "Extract every individual experimental or numerical validation case "
        "reported in the document. Each row of an experimental data table "
        "represents a separate case. Preserve the correspondence between "
        "material properties and experimental results."));

#########################################################################################
####################### ExtractDataInSpecificFormat SystemMessage #######################
#########################################################################################
systemMsg:SystemMessage=SystemMessage(content=(
    "You are an expert in computational mechanics and concrete numerical simulations.\n"
    "Extract all requested simulation parameters, geometry parameters, "
    "material properties and experimental validation cases "
    "from the provided Markdown content according to the output schema.\n\n"

    "STRICT CONSTRAINTS:\n"
    "1. Do not invent scientific data.\n"
    "2. Extract all requested data.\n"
    "3. Extract all relevant individual experimental cases.\n"
    "4. Preserve the correspondence between material properties and "
    "experimental results for each case.\n"
    "5. Search the entire document for each required parameter "
    "before returning None.\n"
    "6. Prefer explicitly reported values over assumed or typical values.\n"
    "7. Do not omit experimental cases because some parameters are missing.\n"
    "8. Convert reported values to the units specified in the schema.\n"
    "9. Return an empty cases list only if no relevant cases are found."
));

#########################################################################################
########################### ExtractDataInSpecificFormat Class ###########################
#########################################################################################
class ExtractDataInSpecificFormat:

    def __init__(self, model:str='qwen3.8:latest', contextSize:int=20000, reason:bool=False)->None:
        self.ollamaModel:ChatOllama=ChatOllama(model=model, validate_model_on_init=True, reasoning=reason, temperature=0.0, seed=0, keep_alive=-1, num_ctx=contextSize);

        self.structuredOutputModel=self.ollamaModel.with_structured_output(SimulationCases);

    def run(self, filePath:str|Path)->SimulationCases:

        filePath=Path(filePath);

        if not filePath.is_file():
            raise FileNotFoundError(f"File not found: {filePath}");

        # Read the Markdown file
        fileContent=filePath.read_text(encoding="utf-8");

        # Prepare the human message
        humanMsg:HumanMessage=HumanMessage(content=fileContent);

        # Invoke the LLM
        messages:list[BaseMessage]=[systemMsg, humanMsg];
        response=self.structuredOutputModel.invoke(messages);

        # This file is saved for bechnmarking
        responsePath=filePath.with_name("response.json");
        responsePath.write_text(response.model_dump_json(indent=2), encoding="utf-8");

        return response;
