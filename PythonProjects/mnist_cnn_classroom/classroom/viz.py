"""Visualization helpers — sample grids, curves, the results table."""
import io
import matplotlib
matplotlib.use("Agg")   # notebooks call plt.show(); Agg is safe in Docker
import matplotlib.pyplot as plt
import torch

from .config import RESULTS, results_columns


def show_samples(data_set, n=3, seed=1):
    """Article §2: display n random samples with their labels."""
    import numpy as np
    rng = np.random.default_rng(seed)
    fig, axes = plt.subplots(1, n, figsize=(3 * n, 3))
    for ax, i in zip(np.atleast_1d(axes), rng.integers(0, len(data_set), n)):
        image, label = data_set[int(i)]
        ax.imshow(image.squeeze(), cmap="gray")
        ax.set_title(f"Label: {label}")
        ax.axis("off")
    plt.tight_layout()
    plt.show()


def plot_history(history, title="Training curves"):
    """Loss + accuracy side by side for one training run."""
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10, 3.5))
    ax1.plot(history["train_loss"], label="train")
    ax1.plot(history["cv_loss"], label="cv")
    ax1.set_title("Loss")
    ax1.set_xlabel("epoch")
    ax1.legend()
    ax2.plot(history["train_acc"], label="train")
    ax2.plot(history["cv_acc"], label="cv")
    ax2.set_title("Accuracy")
    ax2.set_xlabel("epoch")
    ax2.legend()
    fig.suptitle(title)
    plt.tight_layout()
    plt.show()


def results_table(markdown=True):
    """Render the accumulated RESULTS list as a comparison table."""
    if not RESULTS:
        print("No results recorded yet — run some experiments first.")
        return None
    cols = results_columns()
    if markdown:
        lines = ["| " + " | ".join(cols) + " |",
                 "|" + "|".join("---:" if c in ("train_acc", "cv_acc",
                                                "test_acc", "epochs")
                                else "---" for c in cols) + "|"]
        for row in RESULTS:
            vals = []
            for c in cols:
                v = row.get(c)
                if isinstance(v, float) and c.endswith("_acc"):
                    v = f"{v:.4f}"
                elif isinstance(v, float):
                    v = f"{v:.1f}"
                vals.append("" if v is None else str(v))
            lines.append("| " + " | ".join(vals) + " |")
        table = "\n".join(lines)
        print(table)
        return table
    for row in RESULTS:
        print({c: row.get(c) for c in cols})
