"""Data loading and preparation — article sections 2-4.

Two approaches are supported and compared:
  data_mode="pre_materialized"  -> the article's way: build one big tensor for
                                   the whole set up front (60k x 28 x 28)
  data_mode="dataloader"        -> best practice: stream batches from the
                                   Dataset through a DataLoader
And two label schemes:
  labels="class_index" -> integer targets, what CrossEntropyLoss wants
  labels="one_hot"     -> the article's one-hot vectors (needs tweaking to work)
"""
import torch
from torch.utils.data import DataLoader, TensorDataset, random_split
from torchvision.datasets import MNIST
from torchvision.transforms import ToTensor

ROOT = "/workspace/PythonProjects/mnist_cnn_classroom/data"
NUM_CLASSES = 10


def load_mnist(download=True):
    """Article §2-3: load MNIST; ToTensor() scales pixels to [0,1] and adds
    the channel dimension -> tensors of shape (1, 28, 28)."""
    train_data = MNIST(root=ROOT, train=True, transform=ToTensor(),
                       download=download)
    test_data = MNIST(root=ROOT, train=False, transform=ToTensor(),
                      download=download)
    return train_data, test_data


def split_cv_test(test_data, fraction=0.5, seed=42):
    """Article §4: cut the 10k official test set in half -> 5k CV + 5k final test."""
    cv_size = int(fraction * len(test_data))
    test_size = len(test_data) - cv_size
    generator = torch.Generator().manual_seed(seed)
    cv_data, test_data = random_split(test_data, [cv_size, test_size],
                                      generator=generator)
    return cv_data, test_data


def materialize(data_set, labels="class_index"):
    """The article's transform_shape(): build (N, 28, 28) examples + targets.

    labels="one_hot" reproduces the article's one-hot vectors (N, 10);
    labels="class_index" returns plain digit integers (N,) — what
    CrossEntropyLoss actually wants.
    """
    from torch.nn.functional import one_hot

    examples = torch.zeros(size=(len(data_set), 28, 28))
    targets = torch.zeros(size=(len(data_set), 1))
    for i, instance in enumerate(data_set):
        examples[i] = instance[0].reshape(28, 28)
        targets[i] = instance[1]

    if labels == "one_hot":
        targets = one_hot(targets.long(), NUM_CLASSES).squeeze()
    else:
        targets = targets.long().squeeze()
    return examples, targets


def make_loaders(train_data, cv_data, batch_size=32,
                 data_size="subset_5k", labels="class_index"):
    """Build the DataLoader(s) the training loop consumes.

    data_size="subset_5k" reproduces the article (5,000 train samples);
    data_size="full_60k" uses the whole training set.
    """
    if data_size == "subset_5k":
        train_subset = torch.utils.data.Subset(train_data,
                                               range(5000))
    else:
        train_subset = train_data

    train_loader = DataLoader(train_subset, batch_size=batch_size, shuffle=True)
    # CV set: the article evaluates the whole CV set in one go; we stream it
    # so the same loop works for any size.
    cv_loader = DataLoader(cv_data, batch_size=512, shuffle=False)
    return train_loader, cv_loader


def load_all(data_size="subset_5k", labels="class_index",
             batch_size=32, download=True):
    """One-call convenience: returns (train_loader, cv_loader,
    cv_examples, cv_targets) where the cv tensors are also materialized
    for the final evaluation helpers."""
    train_data, test_data = load_mnist(download=download)
    cv_data, test_data = split_cv_test(test_data)
    train_loader, cv_loader = make_loaders(
        train_data, cv_data, batch_size=batch_size,
        data_size=data_size, labels=labels)
    cv_x, cv_y = materialize(cv_data, labels=labels)
    test_x, test_y = materialize(test_data, labels=labels)
    return train_loader, cv_loader, (cv_x, cv_y), (test_x, test_y)
