import os
import matplotlib.pyplot as plt

# Default output directory pointing to 'src/ml/image' relative to 'src/ml/code'
DEFAULT_IMAGE_DIR = os.path.join(os.path.dirname(__file__), "..", "image")

def enable_auto_pdf_export(output_dir=DEFAULT_IMAGE_DIR, dpi=300):
    """
    Globally overrides `plt.show()` to automatically save all rendered Matplotlib figures
    as high-resolution vector PDFs into the specified image directory for LaTeX integration.

    Parameters:
        output_dir (str): Directory where exported PDF figures will be stored. Defaults to '../image'.
        dpi (int): Resolution quality for rasterized components within vector graphics.
    """
    os.makedirs(output_dir, exist_ok=True)
    _fig_count = 1
    _original_show = plt.show

    def auto_save_show(*args, **kwargs):
        nonlocal _fig_count
        pdf_path = os.path.join(output_dir, f"figure_{_fig_count:02d}.pdf")
        # Save figure as vector PDF prior to displaying
        plt.savefig(pdf_path, bbox_inches='tight', format='pdf', dpi=dpi)
        print(f" [PDF Exported] -> {os.path.abspath(pdf_path)}")
        _fig_count += 1
        _original_show(*args, **kwargs)

    # Monkey-patch the standard plt.show() function
    plt.show = auto_save_show


def save_pdf(fig_name, output_dir=DEFAULT_IMAGE_DIR, dpi=300):
    """
    Saves the currently active Matplotlib figure as a vector PDF with a meaningful custom filename
    into the specified target image directory.

    Parameters:
        fig_name (str): Meaningful name for the figure (e.g., 'shap_waterfall', 'confusion_matrix').
        output_dir (str): Directory where the PDF file will be saved. Defaults to '../image'.
        dpi (int): Resolution quality for rasterized components within vector graphics.
    """
    os.makedirs(output_dir, exist_ok=True)
    pdf_path = os.path.join(output_dir, f"{fig_name}.pdf")
    
    # Save active figure with tight bounding box for seamless LaTeX inclusion
    plt.savefig(pdf_path, bbox_inches='tight', format='pdf', dpi=dpi)
    print(f" [Saved Figure] -> {os.path.abspath(pdf_path)}")
