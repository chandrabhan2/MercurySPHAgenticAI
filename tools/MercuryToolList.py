## @file MercuryToolList.py
# @brief UTF-8 file operations and MercuryDPM build, simulation and rendering tools.
# @warning Concurrent filesystem changes can bypass path checks; writes may be partial.
# @todo Add read-size limits and protection against concurrent path changes.

from pathlib import Path;
import subprocess;
import shutil;

#########################################################################################
#################################### FileTools Class ####################################
#########################################################################################
## @brief Read, search, append and patch files under a configured root.
# @todo Extract shared path validation into a private helper.
class FileTools:
    ## @brief Configure an existing root directory.
    # @param rootPath Directory within which file operations are allowed.
    def __init__(self, rootPath:str|Path):
        self._root=Path(rootPath).resolve(strict=True);

        if not self._root.is_dir():
            raise NotADirectoryError(self._root);

    ## @brief Read an entire UTF-8 file into memory.
    # @param path Existing file path relative to the root.
    # @return File contents.
    def readFile(self, path:str|Path)->str:
        """Read a file and return its content as UTF-8 text."""
        relativePath=Path(path);
        candidate=(self._root / relativePath).resolve(strict=True);

        if not candidate.is_relative_to(self._root):
            raise PermissionError("Access outside root_path is not allowed");

        if not candidate.is_file():
            raise ValueError(f"Not a file: {candidate}");

        data=candidate.read_text(encoding="utf-8");
        print("number of words read: ", len(data.split()));
        return candidate.read_text(encoding="utf-8");

    ## @brief Append UTF-8 text, creating missing files and parent directories.
    # @param path Destination relative to the root.
    # @param content Text to append; no newline is added automatically.
    # @return Success message containing the destination path.
    # @todo Rename to append_file to make the behavior explicit.
    def writeFile(self, path:str|Path, content:str)->str:
        """Append UTF-8 text to a path relative to the root.
        Create the file and any missing parent directories as needed.
        No newline is added automatically. Return the destination path in a
        success message."""

        relativePath=Path(path);
        if relativePath.is_absolute():
            raise ValueError("Provide a path relative to root_path");

        candidate=(self._root / relativePath).resolve();

        if not candidate.is_relative_to(self._root):
            raise PermissionError("Access outside root_path is not allowed");

        candidate.parent.mkdir(parents=True, exist_ok=True);

        with candidate.open(mode="a", encoding="utf-8") as destination:
            destination.write(content);
        return f"File is successfully written at {candidate}.";

    ## @brief Find files containing every keyword, ignoring case.
    # @param keywords Non-empty search strings.
    # @return Sorted paths of matching files.
    def findFile(self, keywords:list[str])->list[str]:
        """Return paths of files containing all the given keywords.
        The search is recursive and case-insensitive.
        Keywords can appear anywhere within the file.
        """

        if not keywords or any(not keyword.strip() for keyword in keywords):
            raise ValueError("Provide non-empty keywords");

        matched_files=None;
        for keyword in keywords:
            result=subprocess.run(["rg", "-ilF", "--", keyword, str(self._root)], text=True, capture_output=True);

            if result.returncode not in (0, 1):
                raise RuntimeError(result.stderr);

            files=set(result.stdout.splitlines());
            if matched_files is None:
                matched_files=files;
            else:
                matched_files&=files;

            if not matched_files:
                return [];

        return sorted(matched_files) if matched_files is not None else [];

    ## @brief Search for a keyword within a specified file.
    # @param path File path relative to the root directory.
    # @param keyword Keyword to search for.
    # @return Matching lines with their line numbers.
    def searchFile(self, path:str, keyword:str)->str:
        """Search for a keyword within a specified file."""

        relative_path=Path(path);
        candidate=(self._root / relative_path).resolve(strict=True);

        if not candidate.is_relative_to(self._root):
            raise PermissionError("Access outside root_path is not allowed");

        if not candidate.is_file():
            raise ValueError(f"Not a file: {candidate}");

        if not keyword.strip():
            raise ValueError("Keyword cannot be empty");

        matches=[];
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
    def readLines(self, path:str|Path, startLine:int, endLine:int)->str:
        """Return the requested lines of a UTF-8 file with their line numbers.
        Line numbers start at 1, and both endpoints are inclusive. Trailing
        whitespace is stripped from each selected line."""

        if startLine < 1 or endLine < startLine:
            raise ValueError("Invalid line range");

        relative_path=Path(path);
        candidate=(self._root / relative_path).resolve(strict=True);

        if not candidate.is_relative_to(self._root):
            raise PermissionError("Access outside root_path is not allowed");

        if not candidate.is_file():
            raise ValueError(f"Not a file: {candidate}");

        selectedLines=[];
        with candidate.open("r", encoding="utf-8") as source:
            for lineNumber, line in enumerate(source, start=1):
                if lineNumber > endLine:
                    break;

                if lineNumber >= startLine:
                    selectedLines.append(f"{lineNumber}: {line.rstrip()}");

        return "\n".join(selectedLines);

    ## @brief Replace an exact text block in a file.
    # @param path File path relative to the root.
    # @param oldText Existing text to replace.
    # @param newText Replacement text.
    # @return Success message.
    def patchFile(self, path:str|Path, oldText:str, newText:str)->str:
        """Replace one exact occurrence of oldText with newText in a UTF-8 file.
        Raise ValueError if oldText is empty, missing, or appears more than
        once. Return the patched path in a success message."""

        relativePath=Path(path);
        candidate=(self._root / relativePath).resolve(strict=True);

        if not candidate.is_relative_to(self._root):
            raise PermissionError("Access outside root_path is not allowed");

        if not candidate.is_file():
            raise ValueError(f"Not a file: {candidate}");

        if not oldText:
            raise ValueError("old_text cannot be empty");

        content=candidate.read_text(encoding="utf-8");
        occurrences=content.count(oldText);

        if occurrences == 0:
            raise ValueError("Target text not found");

        if occurrences > 1:
            raise ValueError("Target text appears multiple times");

        updatedContent=content.replace(oldText, newText, 1);
        candidate.write_text(updatedContent, encoding="utf-8");

        return f"Successfully patched {candidate}";

#########################################################################################
########################## Simulation compilation and execution #########################
#########################################################################################
## @brief Clean, configure and build a simulation target.
# @param target Name of the Make target to build.
# @param buildDir Build directory to delete and recreate before configuration.
# @return Build status and the command output or error details.
def compileSimulation(target:str, buildDir:Path|str)->tuple[bool, str]:
    """Clean, configure and build a MercuryDPM simulation target."""

    buildDir:Path=Path(buildDir).expanduser().resolve();

    try:
        # Remove existing build directory.
        if buildDir.exists():
            shutil.rmtree(buildDir);

        # Create new build directory.
        buildDir.mkdir(parents=True);

        # Configure using CMake.
        result=subprocess.run(["cmake", ".."], cwd=buildDir, text=True, capture_output=True);

        if result.returncode != 0:
            return False, result.stdout + result.stderr;

        result=subprocess.run(["make", "-j8", "--", target], cwd=buildDir/"Drivers"/"SPH", text=True, capture_output=True);

        if result.returncode != 0:
            return False, result.stderr or result.stdout;
        print(result.stdout);
        return True, result.stdout;

    except OSError as error:
        return False, str(error);


## @brief Run a compiled simulation from the SPH build directory.
# @param target Name of the simulation executable.
# @param runDir Directory containing the executable.
# @param oneStep Use a short time limit for a single step from time zero.
# @return Run status and the command output or error details.
def runSimulation(target:str, runDir:Path, *, oneStep:bool=False)->tuple[bool, str]:
    """Run a compiled MercuryDPM simulation and report the result."""
    command=[f"./{target}"];
    if oneStep:
        # MercuryDPM checks time < tmax before stepping. For fresh SPH runs
        # starting at zero, end below the first positive physical time step.
        command.extend(["-tmax", "1e-30"]);

    try:
        result=subprocess.run(command, cwd=runDir, text=True, capture_output=True);
    except OSError as error:
        return False, str(error);

    if result.returncode != 0:
        return False, result.stdout + result.stderr;

    return True, result.stdout;

#########################################################################################
############################## Simulation image generation ##############################
#########################################################################################
## @brief Render three orthographic views with ParaView.
# @param vtuPath Particle VTU file to render.
# @return Render status and command output or error details.
def generateSimulationImages(vtuPath:Path|str)->tuple[bool, str]:
    """Render XY, YZ and ZX views beside the particle VTU file."""
    script=Path(__file__).resolve().parents[1] / "agents" / "GenerateImages.py";
    try:
        source=Path(vtuPath).resolve();
        if not source.is_file():
            return False, f"VTU file not found: {source}";
        if not script.is_file():
            return False, f"Renderer not found: {script}";

        images=[
            source.with_name(f"{source.stem}_{view}.png") for view in ("XY", "YZ", "ZX")
        ];
        previous={p: p.stat().st_mtime_ns for p in images if p.is_file()};
        result=subprocess.run(["pvpython", "--force-offscreen-rendering", str(script), str(source)], cwd=source.parent,
            text=True, capture_output=True);
        if result.returncode:
            return False, (result.stderr or result.stdout or f"pvpython exited with code {result.returncode}");

        for image in images:
            if not image.is_file() or image.stat().st_mtime_ns == previous.get(image):
                return False, f"ParaView did not write {image}";
            with image.open("rb") as stream:
                if stream.read(8) != b"\x89PNG\r\n\x1a\n":
                    return False, f"Invalid PNG: {image}";
        return True, result.stdout;
    except OSError as error:
        return False, str(error);
