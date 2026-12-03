## @file toolList.py
# @brief UTF-8 file tools restricted to a caller-supplied root.
# @warning Concurrent filesystem changes can bypass path checks; writes may be partial.
# @todo Add read-size limits and protection against concurrent path changes.
from pathlib import Path
import subprocess

## @brief Read and append files using paths relative to one root.
# @todo Extract shared path validation into a private helper.
class FileTools:
    ## @brief Configure an existing root directory.
    # @param root_path Directory within which file operations are allowed.
    def __init__(self, rootPath: str | Path):
        self._root = Path(rootPath).resolve(strict=True);

        if not self._root.is_dir():
            raise NotADirectoryError(self._root);

    ## @brief Read an entire UTF-8 file into memory.
    # @param path Existing file path relative to the root.
    # @return File contents.
    def readFile(self, path: str | Path) -> str:
        """Read a file and return its content as UTF-8 text."""
        relativePath=Path(path);

        candidate=(self._root / relativePath).resolve(strict=True);

        if not candidate.is_relative_to(self._root):
            raise PermissionError("Access outside root_path is not allowed");

        if not candidate.is_file():
            raise ValueError(f"Not a file: {candidate}");

        return candidate.read_text(encoding="utf-8");

    ## @brief Append UTF-8 text, creating missing files and parent directories.
    # @param path Destination relative to the root.
    # @param content Text to append; no newline is added automatically.
    # @return Success message containing the destination path.
    # @todo Rename to append_file to make the behavior explicit.
    def writeFile(self, path: str | Path, content:str) -> str:
        """Append UTF-8 text to a path relative to the root.
        Create the file and any missing parent directories as needed.
        No newline is added automatically. Return the destination path in a
        success message."""

        relativePath=Path(path);

        if relativePath.is_absolute():
            raise ValueError("Provide a path relative to root_path");

        candidate=(self._root/relativePath).resolve();

        if not candidate.is_relative_to(self._root):
            raise PermissionError("Access outside root_path is not allowed");

        candidate.parent.mkdir(parents=True, exist_ok=True);
        
        with candidate.open(mode='a', encoding='utf-8') as destination:
            destination.write(content);
        return f"File is successfully written at {candidate}."

    def findFile(self, keywords: list[str]) -> list[str]:
        """Return paths of files containing all the given keywords.
        The search is recursive and case-insensitive.
        Keywords can appear anywhere within the file.
        """

        if not keywords or any(not keyword.strip() for keyword in keywords):
            raise ValueError("Provide non-empty keywords");

        matched_files = None;

        for keyword in keywords:
            result = subprocess.run(["rg", "-ilF", "--", keyword, str(self._root)],text=True, capture_output=True);

            if result.returncode not in (0, 1):
                raise RuntimeError(result.stderr);

            files = set(result.stdout.splitlines());

            if matched_files is None:
                matched_files = files;
            else:
                matched_files &= files;

            if not matched_files:
                return [];

        return sorted(matched_files) if matched_files is not None else [];

    ## @brief Search for a keyword within a specified file.
    # @param path File path relative to the root directory.
    # @param keyword Keyword to search for.
    # @return Matching lines with their line numbers.
    def searchFile(self, path: str, keyword: str) -> str:
        """Search for a keyword within a specified file."""

        relative_path = Path(path);

        candidate = (self._root / relative_path).resolve(strict=True);

        if not candidate.is_relative_to(self._root):
            raise PermissionError("Access outside root_path is not allowed");

        if not candidate.is_file():
            raise ValueError(f"Not a file: {candidate}");

        if not keyword.strip():
            raise ValueError("Keyword cannot be empty");

        matches = [];

        with candidate.open("r", encoding="utf-8") as file:
            for lineNumber, line in enumerate(file, start=1):
                if keyword.lower() in line.lower():
                    matches.append(f"{lineNumber}: {line.rstrip()}");

        if not matches:
            return f"No matches found for '{keyword}'";

        return "\n".join(matches);

    ## @brief Read a specific range of lines from a file.
    # @param path File path relative to the root.
    # @param startLine First line to read (1-based).
    # @param endLine Last line to read (inclusive).
    # @return Selected lines with line numbers.
    def readLines(self, path: str | Path, startLine: int, endLine: int) -> str:
        """Return the requested lines of a UTF-8 file with their line numbers.
        Line numbers start at 1, and both endpoints are inclusive. Trailing
        whitespace is stripped from each selected line."""

        if startLine < 1 or endLine < startLine:
            raise ValueError("Invalid line range");

        relative_path = Path(path);

        candidate = (self._root / relative_path).resolve(strict=True);

        if not candidate.is_relative_to(self._root):
            raise PermissionError("Access outside root_path is not allowed");

        if not candidate.is_file():
            raise ValueError(f"Not a file: {candidate}");

        selectedLines = [];

        with candidate.open("r", encoding="utf-8") as source:
            for lineNumber, line in enumerate(source, start=1):

                if lineNumber > endLine:
                    break;

                if lineNumber >= startLine:
                    selectedLines.append(f"{lineNumber}: {line.rstrip()}");

        return "\n".join(selectedLines);

    ## @brief Replace an exact text block in a file.
    # @param path File path relative to the root.
    # @param old_text Existing text to replace.
    # @param new_text Replacement text.
    # @return Success message.
    def patchFile(self, path: str | Path, oldText: str, newText: str) -> str:
        """Replace one exact occurrence of oldText with newText in a UTF-8 file.
        Raise ValueError if oldText is empty, missing, or appears more than
        once. Return the patched path in a success message."""
        
        relativePath = Path(path);

        candidate = (self._root / relativePath).resolve(strict=True);

        if not candidate.is_relative_to(self._root):
            raise PermissionError("Access outside root_path is not allowed");

        if not candidate.is_file():
            raise ValueError(f"Not a file: {candidate}");

        if not oldText:
            raise ValueError("old_text cannot be empty");

        content = candidate.read_text(encoding="utf-8");

        occurrences = content.count(oldText);

        if occurrences == 0:
            raise ValueError("Target text not found");

        if occurrences > 1:
            raise ValueError("Target text appears multiple times");

        updatedContent = content.replace(oldText, newText, 1);

        candidate.write_text(updatedContent, encoding="utf-8");

        return f"Successfully patched {candidate}";

## @brief Build a simulation target with Make.
# @param target Name of the Make target to build.
# @return Build status and the command output or error details.
def compileSimulation(target: str, buildDir:Path) -> tuple[bool, str]:
    """Build a MercuryDPM simulation target and report the result."""
    try:
        result=subprocess.run(["make", "-j8", "--", target], cwd=buildDir, text=True, capture_output=True);
    except OSError as error:
        return False, str(error);

    if result.returncode != 0:
        return False, result.stdout + result.stderr;

    return True, result.stdout;


## @brief Run a compiled simulation from the SPH build directory.
# @param target Name of the simulation executable.
# @return Run status and the command output or error details.
def runSimulation(target: str, runDir:Path) -> tuple[bool, str]:
    """Run a compiled MercuryDPM simulation and report the result."""
    try:
        result = subprocess.run([f"./{target}"], cwd=runDir, text=True, capture_output=True);
    except OSError as error:
        return False, str(error);
        
    if result.returncode != 0:
        return False, result.stdout + result.stderr;
        
    return True, result.stdout;


from pydantic import BaseModel, Field
class Parameters(BaseModel):
    height:       float = Field(gt=0, description="Slump cone height (m)")
    baseDiameter: float = Field(gt=0, description="Base diameter (m)")
    topDiameter:  float = Field(gt=0, description="Top diameter (m)")
    density:      float = Field(gt=0, description="Concrete density (kg/m³)")
    viscosity:    float = Field(gt=0, description="Plastic viscosity (Pa·s)")
    yieldStress:  float = Field(ge=0, description="Yield stress (Pa)")

#@tools
def requiredParameters()->dict:
    """Collect the required parameters from the user for a slump cone simulation."""
    values={};

    for name, field in Parameters.model_fields.items():
        values[name]=float(input(f"{field.description}"));

    parameters = Parameters(**values);

    return parameters.model_dump();



