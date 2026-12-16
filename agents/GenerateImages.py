from paraview.simple import *;
from paraview.simple import _DisableFirstRenderCameraReset;
from pathlib import Path;
import builtins;
import math;
import sys;

#########################################################################################
############################# Particle data and render view #############################
#########################################################################################
_DisableFirstRenderCameraReset();

# Read the input file.
filePath=Path(sys.argv[1]).resolve();

if not filePath.is_file():
    raise FileNotFoundError(f"File not found:{filePath}");

reader=XMLUnstructuredGridReader(FileName=[str(filePath)]);
reader.UpdatePipeline();

if reader.GetDataInformation().GetNumberOfPoints()==0:
    raise ValueError("The VTK file contains no points.");

# MercuryDPM can export point coordinates without any renderable cells.
particles=reader;
if reader.GetDataInformation().GetNumberOfCells()==0:
    particles=ProgrammableFilter(Input=reader);
    particles.OutputDataSetType="vtkPolyData";
    particles.Script="""
from vtkmodules.vtkFiltersGeneral import vtkVertexGlyphFilter
vertices=vtkVertexGlyphFilter();
vertices.SetInputData(self.GetInputDataObject(0, 0));
vertices.Update();
self.GetOutputDataObject(0).ShallowCopy(vertices.GetOutput());
""";
    particles.UpdatePipeline();
    if particles.GetDataInformation().GetNumberOfCells()!=reader.GetDataInformation().GetNumberOfPoints():
        raise RuntimeError("Could not create a vertex for each particle.");

renderView=GetActiveViewOrCreate("RenderView");
particleDisplay=Show(particles, renderView);
particleDisplay.Representation="Points";
particleDisplay.PointSize=3;

particleDisplay.ColorArrayName=["POINTS", ""];
particleDisplay.AmbientColor=[0.1, 0.2, 0.6];
particleDisplay.DiffuseColor=[0.1, 0.2, 0.6];

renderView.ViewSize=[1200, 1200];
renderView.CameraParallelProjection=1;
renderView.OrientationAxesVisibility=1;

#########################################################################################
############################### Camera position and scale ###############################
#########################################################################################
bounds=reader.GetDataInformation().GetBounds();


# Calculate the centre of the bounding box.
centreX=(bounds[0]+bounds[1])/2;
centreY=(bounds[2]+bounds[3])/2;
centreZ=(bounds[4]+bounds[5])/2;

centre=[centreX, centreY, centreZ];

# Calculate the dimensions of the bounding box.
lengthX=bounds[1]-bounds[0];
lengthY=bounds[3]-bounds[2];
lengthZ=bounds[5]-bounds[4];

# Calculate the diagonal length.
distance=math.sqrt(lengthX**2+lengthY**2+lengthZ**2);

if distance<=0:
    raise ValueError("Invalid domain dimensions.");

# Set a common physical scale for all three images.
renderView.CameraParallelScale=0.6*builtins.max(lengthX, lengthY, lengthZ);

#########################################################################################
########################### Orthographic views and screenshots ##########################
#########################################################################################
# Define camera orientations.
views={"XY":([0, 0, 1], [0, 1, 0]), "YZ":([1, 0, 0], [0, 0, 1]), "ZX":([0, 1, 0], [0, 0, 1])};

for name, (direction, viewUp) in views.items():

    renderView.CameraFocalPoint=centre;

    cameraX=centreX+3*distance*direction[0];
    cameraY=centreY+3*distance*direction[1];
    cameraZ=centreZ+3*distance*direction[2];

    renderView.CameraPosition=[cameraX, cameraY, cameraZ];

    renderView.CameraViewUp=viewUp;

    Render(renderView);

    outputPath=filePath.parent/f"{filePath.stem}_{name}.png";

    SaveScreenshot(str(outputPath), renderView, ImageResolution=[1200, 1200]);

    print(f"Image saved: {outputPath}");
