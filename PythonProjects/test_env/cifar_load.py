#!/usr/bin/env python3
""" matplotlib_show.py - Display CIFAR-10 images with optional cached loading """

import cv2
import matplotlib.pyplot as plt
import numpy as np
import os

TEMP_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "temp")
CACHE_FILE = os.path.join(TEMP_DIR, "first_10_test_images.npz")


def ensure_temp_dir():
    """Create the temp directory if it doesn't exist."""
    os.makedirs(TEMP_DIR, exist_ok=True)


def save_first_10_images(test_images):
    """Save the first 10 test images to the temp folder for caching."""
    first_10 = test_images[:10]
    np.savez(CACHE_FILE, images=first_10)
    print(f"Saved first 10 images to {CACHE_FILE}")


def load_cached_first_10_images():
    """Load the first 10 images from the temp cache if it exists."""
    if os.path.exists(CACHE_FILE):
        data = np.load(CACHE_FILE)
        return data["images"]
    return None

from pathlib import Path
import shutil


def ensure_cifar_in_keras_cache() -> bool:
    """
    If we have a locally downloaded CIFAR-10 archive, copy it to the
    location keras.datasets.cifar10.load_data() expects.
    """
    dataset_dir = Path.cwd() / "datasets"

    # Your existing local archive
    local_tar = dataset_dir / "cifar-10-python.tar.gz"

    if not local_tar.exists():
        print("Local CIFAR archive not found.")
        return False

    # Keras expects this filename in its cache
    keras_cache_dir = Path.home() / ".keras" / "datasets"
    keras_cache_dir.mkdir(parents=True, exist_ok=True)

    # keras_tar = keras_cache_dir / "cifar-10-batches-py.tar.gz"
    keras_tar = keras_cache_dir / "cifar-10-batches-py-target_archive"

    # Copy if missing or size differs
    if (
        not keras_tar.exists()
        or keras_tar.stat().st_size != local_tar.stat().st_size
    ):
        print(f"Copying {local_tar} -> {keras_tar}")
        shutil.copy2(local_tar, keras_tar)
    else:
        print("Keras cache already contains matching CIFAR archive.")
    return True

def load_first_10_images():
    """Load CIFAR-10 data, using cached images if available.

    Checks if the first 10 test images exist in the temp folder.
    If they do, loads them from disk and skips the full CIFAR-10 download.
    Otherwise, loads from CIFAR-10, normalizes, and saves the first 10 images to temp.
    """
    ensure_temp_dir()

    # Try to load cached first 10 images
    cached_images = load_cached_first_10_images()
    if cached_images is not None:
        print("Loading first 10 images from cache...")
        global test_images
        test_images = cached_images
        return test_images
    
    _, _, test_images, _ = load_full_cifar10()
    
    # Normalize pixel values first
    test_images = test_images / 255.0

    # Save the first 10 images (already normalized) to temp folder for future runs
    save_first_10_images(test_images)

    return test_images

def load_full_cifar10():
    if not ensure_cifar_in_keras_cache():
        # Cache miss: load full CIFAR-10 dataset
        print("Cache miss - loading full CIFAR-10 dataset...")
        from tensorflow.keras.utils import get_file
        from pathlib import Path

        dataset_dir = Path.cwd() / "datasets"
        cifar_10_tar = "cifar-10-python.tar.gz"
        if not os.path.exists(cifar_10_tar):
            get_file(
                fname=cifar_10_tar,
                origin="https://www.cs.toronto.edu/~kriz/cifar-10-python.tar.gz",
                cache_dir=str(Path.cwd()),
                cache_subdir="datasets",
                extract=True
            )
        print(f"Dataset extracted to: {dataset_dir}")
    else:
        print("\n### Using locally cached CIFAR-10 dataset in Keras cache. ###\n")

    from tensorflow.keras.datasets import cifar10
    (train_images, train_labels), (test_images, test_labels) = cifar10.load_data()

    return train_images, train_labels, test_images, test_labels
