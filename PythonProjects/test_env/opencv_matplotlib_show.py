#!/usr/bin/env python3
""" matplotlib_show.py - Display CIFAR-10 images with optional cached loading """
import cv2
import matplotlib
matplotlib.use("TkAgg")  # Use TkAgg backend for matplotlib, required for cv2 and matplotlib to work together

import matplotlib.pyplot as plt
import numpy as np

from cifar_load import load_first_10_images


def display_first_image(test_images):
    print("Display the first test image using matplotlib.")
    plt.imshow(test_images[0])
    plt.axis("off")
    plt.show(block=True)  # Block execution until the plot window is closed
    print("Display the first test image using OpenCV.")
    cv2.imshow("First Test Image", (test_images[0] * 255).astype(np.uint8))
    cv2.waitKey(0)
    cv2.destroyAllWindows()

def display_plots():

    def on_close(event):
        global plot_closed
        plot_closed = True
        print(f"✓ Plot window closed!")

    # Create data
    x = np.linspace(0, 10, 100)
    y1 = np.sin(x)
    y2 = np.cos(x)

    # Store figure numbers before plotting
    fig_nums_before = plt.get_fignums()

    # --- Plot 1: Single figure with two subplots ---
    plt.figure(figsize=(8, 4))
    plt.subplot(1, 2, 1)
    plt.plot(x, y1, 'b-', label='sin(x)')
    plt.title('Sine Wave')
    plt.legend()
    plt.grid(True)

    # --- Plot 2: Second subplot in same figure ---
    plt.subplot(1, 2, 2)
    plt.plot(x, y2, 'r-', label='cos(x)')
    plt.title('Cosine Wave')
    plt.legend()
    plt.grid(True)

    # ===== RENDERING CHECKS / ASSERTIONS =====

    # 1. Get figure numbers AFTER plotting
    fig_nums_after = plt.get_fignums()

    # Assertion 1: At least one figure was created
    assert len(fig_nums_after) > len(fig_nums_before), "No figures were created!"

    # Assertion 2: Exactly 1 new figure was created (both subplots are in one figure)
    assert len(fig_nums_after) - len(fig_nums_before) == 1, \
        f"Expected 1 figure, got {len(fig_nums_after) - len(fig_nums_before)}"

    # Assertion 3: Figure numbers are sequential (new figure is the last one)
    new_fig_num = fig_nums_after[-1]
    expected_new_fig = len(fig_nums_before) + 1 if fig_nums_before else 1
    assert new_fig_num == expected_new_fig, \
        f"Figure number mismatch: expected {expected_new_fig}, got {new_fig_num}"

    # Optional: Verify figure properties
    for fig_num in fig_nums_after:
        fig = plt.figure(fig_num)
        assert fig is not None, f"Figure {fig_num} could not be retrieved"
        assert fig.get_size_inches()[0] > 0, f"Figure {fig_num} has invalid width"
        assert fig.get_size_inches()[1] > 0, f"Figure {fig_num} has invalid height"

    # Display the plots
    plt.tight_layout()
    # plt.gcf().canvas.mpl_connect('close_event', on_close)
    plt.show(block=True)  # Block execution until the plot window is closed


if __name__ == "__main__":
    # Load the data when module is imported
    test_images = load_first_10_images()
    print(f"test_images shape: {test_images.shape}")
    print(f"test_images dtype: {test_images.dtype}")
    print("Displaying first image...")
    display_first_image(test_images)
    display_plots()