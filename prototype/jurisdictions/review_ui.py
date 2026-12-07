"""Keyboard-accessible WPF windows for the Revit-hosted review."""
import json
import os
import sys
from hashlib import sha256
from pathlib import Path


PRODUCT_NAME = "AccessAbility"


WINDOW_START = """
<Window xmlns="http://schemas.microsoft.com/winfx/2006/xaml/presentation"
        xmlns:x="http://schemas.microsoft.com/winfx/2006/xaml"
        FontFamily="Segoe UI" FontSize="14" Width="790" MinWidth="550"
        WindowStartupLocation="CenterScreen" SizeToContent="Height"
        Background="{DynamicResource Page}" Foreground="{DynamicResource Ink}"
        UseLayoutRounding="True" ShowInTaskbar="True" Topmost="True">
  <Window.Resources>
    <SolidColorBrush x:Key="Page" Color="#F3F6F2"/>
    <SolidColorBrush x:Key="Panel" Color="#FFFFFF"/>
    <SolidColorBrush x:Key="Ink" Color="#252B2C"/>
    <SolidColorBrush x:Key="Muted" Color="#455752"/>
    <SolidColorBrush x:Key="Accent" Color="#52786A"/>
    <SolidColorBrush x:Key="AccentText" Color="#FFFFFF"/>
    <SolidColorBrush x:Key="Stroke" Color="#7F948A"/>
    <SolidColorBrush x:Key="Tint" Color="#E2EBE5"/>
    <Style x:Key="FocusFrame">
      <Setter Property="Control.Template">
        <Setter.Value>
          <ControlTemplate><Border Margin="2" BorderThickness="2" BorderBrush="{DynamicResource Accent}"/></ControlTemplate>
        </Setter.Value>
      </Setter>
    </Style>
    <Style TargetType="TextBlock">
      <Setter Property="TextWrapping" Value="Wrap"/>
    </Style>
    <Style TargetType="Label">
      <Setter Property="Padding" Value="0,0,0,5"/>
      <Setter Property="Foreground" Value="{DynamicResource Ink}"/>
      <Setter Property="FontWeight" Value="SemiBold"/>
    </Style>
    <Style TargetType="TextBox">
      <Setter Property="Padding" Value="9,6"/>
      <Setter Property="MinHeight" Value="38"/>
      <Setter Property="VerticalContentAlignment" Value="Center"/>
      <Setter Property="BorderBrush" Value="{DynamicResource Stroke}"/>
      <Setter Property="FocusVisualStyle" Value="{StaticResource FocusFrame}"/>
    </Style>
    <Style TargetType="ComboBox">
      <Setter Property="Padding" Value="9,5"/>
      <Setter Property="MinHeight" Value="38"/>
      <Setter Property="MaxDropDownHeight" Value="270"/>
      <Setter Property="FocusVisualStyle" Value="{StaticResource FocusFrame}"/>
    </Style>
    <Style TargetType="CheckBox">
      <Setter Property="FocusVisualStyle" Value="{StaticResource FocusFrame}"/>
      <Setter Property="Padding" Value="6"/>
      <Setter Property="VerticalContentAlignment" Value="Center"/>
    </Style>
    <Style TargetType="Button">
      <Setter Property="MinHeight" Value="38"/>
      <Setter Property="MinWidth" Value="100"/>
      <Setter Property="Padding" Value="13,6"/>
      <Setter Property="Margin" Value="8,0,0,0"/>
      <Setter Property="Background" Value="{DynamicResource Panel}"/>
      <Setter Property="Foreground" Value="{DynamicResource Ink}"/>
      <Setter Property="BorderBrush" Value="{DynamicResource Stroke}"/>
      <Setter Property="FocusVisualStyle" Value="{StaticResource FocusFrame}"/>
    </Style>
    <Style x:Key="PrimaryButton" TargetType="Button" BasedOn="{StaticResource {x:Type Button}}">
      <Setter Property="Foreground" Value="{DynamicResource AccentText}"/>
      <Setter Property="Background" Value="{DynamicResource Accent}"/>
      <Setter Property="FontWeight" Value="SemiBold"/>
      <Setter Property="FocusVisualStyle">
        <Setter.Value>
          <Style><Setter Property="Control.Template">
            <Setter.Value><ControlTemplate>
              <Border Margin="3" BorderBrush="{DynamicResource AccentText}" BorderThickness="2"/>
            </ControlTemplate></Setter.Value>
          </Setter></Style>
        </Setter.Value>
      </Setter>
      <Style.Triggers>
        <Trigger Property="IsMouseOver" Value="True">
          <Setter Property="Foreground" Value="{DynamicResource Ink}"/>
          <Setter Property="Background" Value="{DynamicResource Tint}"/>
        </Trigger>
        <Trigger Property="IsEnabled" Value="False">
          <Setter Property="Foreground" Value="{DynamicResource Muted}"/>
          <Setter Property="Background" Value="{DynamicResource Tint}"/>
        </Trigger>
      </Style.Triggers>
    </Style>
  </Window.Resources>
"""
HEADER = """
  <Border DockPanel.Dock="Top" Padding="23,20" Background="{DynamicResource Panel}"
          BorderBrush="{DynamicResource Stroke}" BorderThickness="0,0,0,1">
    <Grid>
      <Grid.ColumnDefinitions><ColumnDefinition Width="Auto"/><ColumnDefinition Width="*"/></Grid.ColumnDefinitions>
      <Image x:Name="ReviewLogo" Width="104" Height="49" Margin="0,0,17,0"
             VerticalAlignment="Center" Focusable="False"/>
      <StackPanel Grid.Column="1">
        <TextBlock x:Name="TitleText" FontSize="28" FontWeight="SemiBold"/>
        <TextBlock x:Name="ProjectText" Margin="0,3,0,0" Foreground="{DynamicResource Muted}"/>
      </StackPanel>
    </Grid>
  </Border>
"""
REVIEW_BODY = """
  <Border DockPanel.Dock="Bottom" Padding="20,15" Background="{DynamicResource Panel}"
          BorderBrush="{DynamicResource Stroke}" BorderThickness="0,1,0,0">
    <DockPanel LastChildFill="True">
      <StackPanel Orientation="Horizontal" DockPanel.Dock="Right">
        <Button x:Name="Cancel" Content="_Cancel" IsCancel="True"/>
        <Button x:Name="Run" Content="_Run review" Style="{StaticResource PrimaryButton}" IsDefault="True"/>
      </StackPanel>
      <TextBlock x:Name="ActionHint" VerticalAlignment="Center" Margin="0,0,16,0"
                 Foreground="{DynamicResource Muted}" AutomationProperties.LiveSetting="Polite"/>
    </DockPanel>
  </Border>
  <ScrollViewer VerticalScrollBarVisibility="Auto" HorizontalScrollBarVisibility="Disabled" Focusable="False">
    <StackPanel Margin="23,18,23,20">
      <TextBlock Text="Project scope" FontSize="19" FontWeight="SemiBold"/>
      <TextBlock Text="Choose the rules and scope for this run." Margin="0,3,0,14" Foreground="{DynamicResource Muted}"/>
      <Grid>
        <Grid.ColumnDefinitions><ColumnDefinition Width="*"/><ColumnDefinition Width="17"/><ColumnDefinition Width="*"/></Grid.ColumnDefinitions>
        <StackPanel Grid.Column="0">
          <Label Content="_Find a profile" Target="{Binding ElementName=Search}"/>
          <TextBox x:Name="Search" TabIndex="0" AutomationProperties.Name="Find a profile"
                   AutomationProperties.HelpText="Search by jurisdiction, edition or profile identifier."/>
          <Label Content="_Building use" Margin="0,12,0,0" Target="{Binding ElementName=Use}"/>
          <ComboBox x:Name="Use" TabIndex="2" AutomationProperties.Name="Building use"/>
        </StackPanel>
        <StackPanel Grid.Column="2">
          <Label Content="_Jurisdiction and edition" Target="{Binding ElementName=Profiles}"/>
          <ComboBox x:Name="Profiles" TabIndex="1" AutomationProperties.Name="Jurisdiction and edition"/>
          <Label Content="_Work type" Margin="0,12,0,0" Target="{Binding ElementName=Work}"/>
          <ComboBox x:Name="Work" TabIndex="3" AutomationProperties.Name="Work type"/>
        </StackPanel>
      </Grid>
      <Border Margin="0,15,0,0" Padding="13,10" Background="{DynamicResource Tint}"
              BorderBrush="{DynamicResource Stroke}" BorderThickness="1" CornerRadius="6">
        <StackPanel>
          <TextBlock x:Name="ProfileStatus" FontWeight="SemiBold" AutomationProperties.LiveSetting="Polite"/>
          <TextBlock x:Name="ProfileEdition" Margin="0,3,0,0"/>
          <TextBlock x:Name="ProfileScope" Margin="0,5,0,0" Foreground="{DynamicResource Muted}"/>
        </StackPanel>
      </Border>
      <WrapPanel Margin="0,12,0,0">
        <Button x:Name="Folder" Content="_Open profiles folder" Margin="0,0,8,6" TabIndex="4"
                AutomationProperties.HelpText="Open the AccessibilityProfiles folder next to this Revit project."/>
        <Button x:Name="Refresh" Content="Re_load profiles" Margin="0,0,8,6" TabIndex="5"
                AutomationProperties.HelpText="Read any new or edited project profile files."/>
      </WrapPanel>
      <Expander x:Name="ImportIssues" Header="Profile import messages" Visibility="Collapsed" TabIndex="6">
        <TextBlock x:Name="ImportText" Margin="4,6,4,12" Foreground="{DynamicResource Muted}"/>
      </Expander>
      <Separator Margin="0,11,0,11"/>
      <TextBlock Text="Review outputs" FontSize="19" FontWeight="SemiBold"/>
      <CheckBox x:Name="WriteViews" Content="Create red review _views and the issue schedule" Margin="0,6,0,0" TabIndex="7"/>
      <TextBlock Text="The review always saves a report with measured values, limits and any missing evidence."
                 Foreground="{DynamicResource Muted}" Margin="0,3,0,0"/>
    </StackPanel>
  </ScrollViewer>
"""
RESULT_BODY = """
  <Border DockPanel.Dock="Bottom" Padding="20,15" Background="{DynamicResource Panel}"
          BorderBrush="{DynamicResource Stroke}" BorderThickness="0,1,0,0">
    <WrapPanel HorizontalAlignment="Right">
      <Button x:Name="Copy" Content="_Copy summary" Margin="0,0,8,4"/>
      <Button x:Name="Folder" Content="Open output _folder" Margin="0,0,8,4"/>
      <Button x:Name="Report" Content="_Open issue report" Style="{StaticResource PrimaryButton}" Margin="0,0,8,4"/>
      <Button x:Name="Close" Content="Clo_se" IsCancel="True" Margin="0,0,0,4"/>
    </WrapPanel>
  </Border>
  <ScrollViewer VerticalScrollBarVisibility="Auto" HorizontalScrollBarVisibility="Disabled" Focusable="False">
    <StackPanel Margin="23,18,23,20">
      <TextBlock x:Name="EditionText" FontWeight="SemiBold" FontSize="17"/>
      <Border Margin="0,15,0,0" Padding="14" Background="{DynamicResource Tint}"
              BorderBrush="{DynamicResource Stroke}" BorderThickness="1" CornerRadius="6">
        <StackPanel>
          <TextBlock x:Name="Counts" FontSize="17" FontWeight="SemiBold"/>
          <TextBlock x:Name="Metrics" Margin="0,9,0,0"/>
          <TextBlock Text="Coverage shows how many applicable candidates had enough evidence to decide."
                     Foreground="{DynamicResource Muted}" Margin="0,5,0,0"/>
        </StackPanel>
      </Border>
      <TextBlock x:Name="OutputText" Margin="0,16,0,0"/>
      <TextBlock x:Name="StatusText" Foreground="{DynamicResource Muted}" Margin="0,12,0,0"
                 AutomationProperties.LiveSetting="Polite"/>
    </StackPanel>
  </ScrollViewer>
"""


def review_window(title, project, body):
    clr.AddReference("WindowsBase")
    clr.AddReference("PresentationCore")
    clr.AddReference("PresentationFramework")
    clr.AddReference("System.Xaml")
    from System import Convert
    from System.IO import MemoryStream
    from System.Windows import SystemColors, SystemParameters
    from System.Windows.Interop import WindowInteropHelper
    from System.Windows.Markup import XamlReader
    from System.Windows.Media.Imaging import BitmapCacheOption, BitmapImage

    window = XamlReader.Parse(WINDOW_START + "<DockPanel>" + HEADER + body + "</DockPanel></Window>")
    window.Title = PRODUCT_NAME if title == PRODUCT_NAME else PRODUCT_NAME + " / " + title
    owner = globals().get("REVIEW_OWNER")
    if owner is None:
        from RevitServices.Persistence import DocumentManager
        owner = DocumentManager.Instance.CurrentUIApplication.MainWindowHandle
    WindowInteropHelper(window).Owner = owner
    with MemoryStream(Convert.FromBase64String(REVIEW_LOGO_PNG)) as stream:
        image = BitmapImage()
        image.BeginInit()
        image.CacheOption = BitmapCacheOption.OnLoad
        image.StreamSource = stream
        image.EndInit()
        image.Freeze()
        window.FindName("ReviewLogo").Source = image
    window.MaxHeight = max(280, SystemParameters.WorkArea.Height - 32)
    window.MaxWidth = max(550, SystemParameters.WorkArea.Width - 32)
    if SystemParameters.HighContrast:
        for key, brush in {
            "Page": SystemColors.WindowBrush, "Panel": SystemColors.WindowBrush,
            "Ink": SystemColors.WindowTextBrush, "Muted": SystemColors.WindowTextBrush,
            "Stroke": SystemColors.WindowTextBrush, "Tint": SystemColors.ControlBrush,
            "Accent": SystemColors.HighlightBrush, "AccentText": SystemColors.HighlightTextBrush,
        }.items():
            window.Resources[key] = brush
    window.FindName("TitleText").Text = title
    window.FindName("ProjectText").Text = project
    return window


def search_text(value):
    return getattr(value, "casefold", value.lower)()


def open_review_path(path):
    if sys.platform == "cli":
        from System.Diagnostics import Process, ProcessStartInfo
        info = ProcessStartInfo(str(path))
        info.UseShellExecute = True
        Process.Start(info)
    else:
        os.startfile(str(path))


def user_review_settings(model):
    root = os.environ.get("LOCALAPPDATA")
    if not root:
        return None
    digest = sha256(search_text(str(model)).encode("utf-8")).hexdigest()[:24]
    return Path(root) / "AccessReview" / "projects" / (digest + ".json")


def remembered_review(path):
    if path is None:
        return {}
    try:
        with path.open(encoding="utf-8") as stream:
            data = json.load(stream)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def remember_review(path, settings):
    if path is None:
        return
    try:
        os.makedirs(str(path.parent), exist_ok=True)
        with path.open("w", encoding="utf-8") as stream:
            json.dump(settings, stream, ensure_ascii=False)
    except OSError:
        return


def accessible_profile_dialog(doc, profiles, import_errors, profile_folder, create_views):
    model = Path(doc.PathName)
    window = review_window(PRODUCT_NAME, model.name, REVIEW_BODY)
    item = window.FindName
    from System.Windows import Visibility
    from System.Windows.Controls import ComboBoxItem

    stored = user_review_settings(model)
    prior = remembered_review(stored)
    search, selector = item("Search"), item("Profiles")
    uses, types = item("Use"), item("Work")
    use_codes = ("unconfirmed", "health_post", "non_domestic", "dwelling")
    work_codes = ("new", "alteration")
    for value in ("Choose building use", "Public health post", "Other non-domestic", "Dwelling"):
        uses.Items.Add(value)
    for value in ("New construction", "Existing building / alteration"):
        types.Items.Add(value)
    uses.SelectedIndex = use_codes.index(prior["building_use"]) if prior.get("building_use") in use_codes else 0
    types.SelectedIndex = work_codes.index(prior["work_type"]) if prior.get("work_type") in work_codes else 0
    item("WriteViews").IsChecked = create_views
    result = [None]

    def active_key():
        selected = selector.SelectedItem
        return str(selected.Tag) if selected is not None else ""

    def update(sender=None, args=None):
        key = active_key()
        current = profiles.get(key)
        if current:
            status = ("Imported draft" if current.get("basis_profile_id") else current["status"])
            item("ProfileStatus").Text = "{}  /  {}".format(current["jurisdiction"], status)
            item("ProfileEdition").Text = current["edition"]
            item("ProfileScope").Text = current["applicability"]
        elif key == "legacy":
            item("ProfileStatus").Text = "Existing fixture review"
            item("ProfileEdition").Text = "Existing fixture rules"
            item("ProfileScope").Text = "Screens the tagged entrance fixture or the synthetic health-post geometry."
        else:
            item("ProfileStatus").Text = "No matching profiles"
            item("ProfileEdition").Text = ""
            item("ProfileScope").Text = "Clear the search or reload files from the project profiles folder."
        ready = key == "legacy" or bool(key and uses.SelectedIndex > 0)
        item("Run").IsEnabled = ready
        item("ActionHint").Text = (
            "Ready to review" if ready else "Select a profile and building use to continue."
        )

    def fill(preferred):
        query = search_text(search.Text).split()
        selector.Items.Clear()
        selected = None
        options = [(p["id"], p["jurisdiction"], p["edition"], bool(p.get("basis_profile_id")))
                   for p in profiles.values()]
        options.append(("legacy", "Existing fixture review", "Existing fixture rules", False))
        for key, jurisdiction, edition, imported in options:
            haystack = search_text(" ".join((key, jurisdiction, edition)))
            if any(term not in haystack for term in query):
                continue
            entry = ComboBoxItem()
            entry.Content = jurisdiction + ("  ·  " + edition if imported else "")
            entry.Tag = key
            entry.ToolTip = edition
            selector.Items.Add(entry)
            if key == preferred:
                selected = entry
        if selected is not None:
            selector.SelectedItem = selected
        elif selector.Items.Count:
            selector.SelectedIndex = 0
        item("ImportIssues").Visibility = Visibility.Visible if import_errors else Visibility.Collapsed
        item("ImportIssues").Header = "{} profile import message(s)".format(len(import_errors))
        item("ImportText").Text = "\n".join(import_errors)
        update()

    def open_folder(sender, args):
        try:
            os.makedirs(str(profile_folder), exist_ok=True)
            open_review_path(profile_folder)
        except Exception as error:
            item("ActionHint").Text = "Unable to open profiles folder. " + str(error)

    def reload_profiles(sender, args):
        key = active_key()
        loaded, errors = load_review_profiles(PROFILE_DATA, profile_folder)
        profiles.clear()
        profiles.update(loaded)
        import_errors[:] = errors
        fill(key)
        item("ActionHint").Text = "{} profiles available. {} import messages.".format(len(profiles), len(errors))

    def run(sender, args):
        key = active_key()
        current = profiles.get(key)
        result[0] = {"profile_id": key, "edition": current["edition"] if current else "Existing fixture rules",
                     "building_use": use_codes[uses.SelectedIndex], "work_type": work_codes[types.SelectedIndex],
                     "create_views": bool(item("WriteViews").IsChecked)}
        remember_review(stored, result[0])
        window.DialogResult = True

    search.TextChanged += lambda sender, args: fill(active_key())
    selector.SelectionChanged += update
    uses.SelectionChanged += update
    item("Folder").Click += open_folder
    item("Refresh").Click += reload_profiles
    item("Run").Click += run
    fill(prior.get("profile_id"))
    window.ContentRendered += lambda sender, args: search.Focus()
    window.ShowDialog()
    return result[0]


def show_accessible_results(doc, report, json_path):
    from System.Windows import Clipboard
    window = review_window("Review complete", Path(doc.PathName).name, RESULT_BODY)
    item = window.FindName
    score = report["score"]

    def metric(key):
        value = score.get(key)
        return "{:.1f}%".format(value) if value is not None else "Unavailable"

    edition = report["settings"]["edition"]
    counts = "{Pass} pass  ·  {Fail} fail  ·  {Unable to verify} unable to verify  ·  {Not applicable} not applicable".format(**score)
    metrics = "Screening score {}  ·  Verification coverage {}".format(metric("score_pct"), metric("coverage_pct"))
    item("EditionText").Text = edition
    item("Counts").Text = counts
    item("Metrics").Text = metrics
    outputs = []
    if report.get("views"):
        outputs.append("Red review views are available in the Project Browser.")
    if report.get("revit_issue_schedule"):
        outputs.append("The Revit issue schedule is available under Schedules/Quantities.")
    outputs.append("The output folder contains the report and detailed findings.")
    item("OutputText").Text = "\n".join(outputs)
    errors = [report[key] for key in ("view_error", "revit_issue_schedule_error") if report.get(key)]
    if errors:
        item("StatusText").Text = " ".join(errors)

    def open_path(path):
        try:
            open_review_path(path)
        except Exception as error:
            item("StatusText").Text = "Could not open the output. " + str(error)

    def copy_summary(sender, args):
        try:
            Clipboard.SetText("\n".join((edition, counts, metrics, str(json_path))))
            item("StatusText").Text = "Review summary copied."
        except Exception:
            item("StatusText").Text = "The clipboard is busy. Try again."

    item("Copy").Click += copy_summary
    item("Folder").Click += lambda sender, args: open_path(json_path.parent)
    item("Report").Click += lambda sender, args: open_path(json_path.with_name(json_path.stem + "-issues.html"))
    item("Close").Click += lambda sender, args: window.Close()
    window.ContentRendered += lambda sender, args: item("Report").Focus()
    window.ShowDialog()
