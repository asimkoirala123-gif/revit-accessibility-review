using System.IO;
using Autodesk.Revit.Attributes;
using Autodesk.Revit.DB;
using Autodesk.Revit.UI;
using Dynamo.Applications;

namespace AccessibilityReview;

public sealed class Ribbon : IExternalApplication
{
    public Result OnStartup(UIControlledApplication app)
    {
        var panel = app.CreateRibbonPanel("Accessibility Review");
        var button = (PushButton)panel.AddItem(new PushButtonData(
            "AccessibilityReview", "Check\nAccessibility", typeof(Ribbon).Assembly.Location,
            typeof(ReviewCommand).FullName!));
        button.ToolTip = "Open the accessibility profile selector and review evidence in this project.";
        button.LongDescription = "Run the bundled Dynamo graph to produce a full-floor 3D view, detail plan, issue schedule and exports.";
        return Result.Succeeded;
    }

    public Result OnShutdown(UIControlledApplication app) => Result.Succeeded;
}

[Transaction(TransactionMode.Manual)]
public sealed class ReviewCommand : IExternalCommand
{
    public Result Execute(ExternalCommandData command, ref string message, ElementSet elements)
    {
        if (command.Application.ActiveUIDocument?.Document is not { } doc ||
            doc.IsModelInCloud || !File.Exists(doc.PathName))
        {
            TaskDialog.Show("Accessibility Review", "Open a saved local Revit project.");
            return Result.Cancelled;
        }

        var graph = Path.Combine(Path.GetDirectoryName(typeof(ReviewCommand).Assembly.Location)!,
                                 "Accessibility_Visual_Review.dyn");
        if (!File.Exists(graph))
        {
            message = "The bundled Accessibility_Visual_Review.dyn is missing.";
            return Result.Failed;
        }

        try
        {
            return OpenReview(command, graph);
        }
        catch (Exception error)
        {
            message = $"Unable to start Dynamo for Revit. {error.Message}";
            return Result.Failed;
        }
    }

    private static Result OpenReview(ExternalCommandData command, string graph)
    {
        var data = new DynamoRevitCommandData
        {
            Application = command.Application,
            JournalData = new Dictionary<string, string>
            {
                [JournalKeys.ShowUiKey] = "true",
                [JournalKeys.DynPathKey] = graph,
                [JournalKeys.DynPathExecuteKey] = "false",
                [JournalKeys.ForceManualRunKey] = "true"
            }
        };
        return new DynamoRevit().ExecuteCommand(data);
    }
}
