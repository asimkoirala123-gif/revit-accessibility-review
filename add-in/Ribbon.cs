using System.IO;
using System.Reflection;
using System.Windows.Media.Imaging;
using IronPython.Hosting;
using Microsoft.Scripting.Hosting;
using Autodesk.Revit.Attributes;
using Autodesk.Revit.DB;
using Autodesk.Revit.UI;

namespace AccessibilityReview;

public sealed class Ribbon : IExternalApplication
{
    internal const string ProductName = "AccessAbility";

    public Result OnStartup(UIControlledApplication app)
    {
        var assembly = typeof(Ribbon).Assembly;
        var panel = app.CreateRibbonPanel(ProductName);
        var button = (PushButton)panel.AddItem(new PushButtonData(
            "AccessReview.Open", ProductName, assembly.Location, typeof(ReviewCommand).FullName!));
        button.LargeImage = RibbonImage(assembly, "AccessAbility.32.png");
        button.Image = RibbonImage(assembly, "AccessAbility.16.png");
        button.ToolTip = "Screen disability access in the model";
        button.LongDescription = "Select a code profile and screen modeled door openings, ramp runs, and designated turning spaces. Review the evidence in Revit and in the exported report.";
        return Result.Succeeded;
    }

    public Result OnShutdown(UIControlledApplication app) => Result.Succeeded;

    private static BitmapSource RibbonImage(Assembly assembly, string name)
    {
        using var stream = assembly.GetManifestResourceStream(name)
            ?? throw new InvalidOperationException($"Missing {ProductName} icon {name}.");
        var image = new BitmapImage();
        image.BeginInit();
        image.CacheOption = BitmapCacheOption.OnLoad;
        image.StreamSource = stream;
        image.EndInit();
        image.Freeze();
        return image;
    }
}

[Transaction(TransactionMode.Manual)]
public sealed class ReviewCommand : IExternalCommand
{
    public Result Execute(ExternalCommandData command, ref string message, ElementSet elements)
    {
        if (command.Application.ActiveUIDocument?.Document is not { } doc ||
            doc.IsModelInCloud || !File.Exists(doc.PathName))
        {
            TaskDialog.Show(Ribbon.ProductName, "Open a saved local Revit project to select a code profile.");
            return Result.Cancelled;
        }

        ScriptEngine? engine = null;
        try
        {
            var assembly = typeof(ReviewCommand).Assembly;
            var lib = Path.Combine(Path.GetDirectoryName(assembly.Location)!, "lib");
            engine = Python.CreateEngine();
            engine.SetSearchPaths(new[] { lib });
            engine.Runtime.LoadAssembly(typeof(Document).Assembly);
            var scope = engine.CreateScope();
            scope.SetVariable("REVIEW_DOCUMENT", doc);
            scope.SetVariable("REVIEW_OWNER", command.Application.MainWindowHandle);
            using var stream = assembly.GetManifestResourceStream("AccessReview.py")
                ?? throw new InvalidOperationException("The bundled review script is missing.");
            using var reader = new StreamReader(stream);
            engine.Execute(reader.ReadToEnd(), scope);
            var cancelled = engine.Execute<bool>("run_jurisdiction_review(REVIEW_DOCUMENT, True) == ['Cancelled.']", scope);
            return cancelled ? Result.Cancelled : Result.Succeeded;
        }
        catch (Exception error)
        {
            message = engine?.GetService<ExceptionOperations>().FormatException(error) ?? error.ToString();
            return Result.Failed;
        }
        finally
        {
            engine?.Runtime.Shutdown();
        }
    }
}
