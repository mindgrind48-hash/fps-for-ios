using System.Windows;
using System.Windows.Controls;

namespace MetalHudLauncher.Controls;

public partial class StatusBadge : UserControl
{
    public static readonly DependencyProperty TextProperty = DependencyProperty.Register(
        nameof(Text), typeof(string), typeof(StatusBadge),
        new PropertyMetadata("Not Connected", OnVisualChanged));

    public static readonly DependencyProperty KindProperty = DependencyProperty.Register(
        nameof(Kind), typeof(string), typeof(StatusBadge),
        new PropertyMetadata("offline", OnVisualChanged));

    public StatusBadge()
    {
        InitializeComponent();
        Apply();
    }

    public string Text
    {
        get => (string)GetValue(TextProperty);
        set => SetValue(TextProperty, value);
    }

    public string Kind
    {
        get => (string)GetValue(KindProperty);
        set => SetValue(KindProperty, value);
    }

    private static void OnVisualChanged(DependencyObject d, DependencyPropertyChangedEventArgs e)
    {
        if (d is StatusBadge badge)
        {
            badge.Apply();
        }
    }

    private void Apply()
    {
        if (Label is null || Dot is null || Root is null)
        {
            return;
        }
        Label.Text = Text ?? "";
        var dotKey = "SystemFillColorNeutralBrush";
        var bgKey = "SubtleFillColorSecondaryBrush";
        switch (Kind)
        {
            case "connected":
                dotKey = "SystemFillColorSuccessBrush";
                bgKey = "SystemFillColorSuccessBackgroundBrush";
                break;
            case "preview":
                dotKey = "AccentFillColorDefaultBrush";
                bgKey = "SystemFillColorAttentionBackgroundBrush";
                break;
            case "checking":
                dotKey = "SystemFillColorCautionBrush";
                bgKey = "SystemFillColorCautionBackgroundBrush";
                break;
            case "offline":
                dotKey = "SystemFillColorCriticalBrush";
                bgKey = "SystemFillColorCriticalBackgroundBrush";
                break;
        }
        Dot.SetResourceReference(System.Windows.Shapes.Shape.FillProperty, dotKey);
        Root.SetResourceReference(Border.BackgroundProperty, bgKey);
    }
}
