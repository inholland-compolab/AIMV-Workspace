"""Training + evaluation — article sections 6-8.

train_model() reproduces the article's loop (Adam lr=0.01, LinearLR,
batch 32, torchmetrics accuracy/precision/recall) with these corrections
taught in the notebooks:
  - predictions via argmax on logits (the article rounds softmax probs)
  - epoch loss = mean over batches (the article keeps only the last batch)
  - CV evaluated once per epoch, not once per batch

make_optimizer()/make_scheduler() implement the §7 approach keys.
"""
import time
import torch
from torch import nn
from torchmetrics.classification import Accuracy, Precision, Recall

DEVICE = "cuda" if torch.cuda.is_available() else "cpu"
NUM_CLASSES = 10


def make_optimizer(approach: dict, model):
    """approach["optimizer"]: 'adam_001' (article) | 'sgd_01'."""
    name = approach.get("optimizer", "adam_001")
    if name == "adam_001":
        return torch.optim.Adam(model.parameters(), lr=0.01)
    if name == "adam_003":
        # the best *reproducible* tuning we found: 98.4% test on full 60k
        return torch.optim.Adam(model.parameters(), lr=0.003)
    if name == "sgd_01":
        return torch.optim.SGD(model.parameters(), lr=0.1, momentum=0.9)
    raise ValueError(f"unknown optimizer approach: {name}")


def make_scheduler(approach: dict, optimizer):
    """approach["scheduler"]: 'linearLR' (article) | 'none'."""
    name = approach.get("scheduler", "linearLR")
    if name == "linearLR":
        return torch.optim.lr_scheduler.LinearLR(optimizer)
    return None


def fresh_metrics():
    """One set of train + CV metric trackers (accuracy/precision/recall)."""
    def _set():
        return (Accuracy(task="multiclass", num_classes=NUM_CLASSES).to(DEVICE),
                Precision(task="multiclass", num_classes=NUM_CLASSES).to(DEVICE),
                Recall(task="multiclass", num_classes=NUM_CLASSES).to(DEVICE))
    return _set(), _set()


def evaluate(model, loader, loss_fn, device=DEVICE):
    """Evaluate once over a DataLoader. Returns (loss, accuracy)."""
    model.eval()
    total_loss, total_correct, total_n = 0.0, 0, 0
    with torch.inference_mode():
        for inputs, targets in loader:
            inputs = inputs.to(device)
            targets = targets.to(device).long().squeeze(-1) if targets.dim() > 1 \
                else targets.to(device).long()
            logits = model(inputs)
            total_loss += loss_fn(logits, targets).item() * len(targets)
            total_correct += (logits.argmax(dim=1) == targets).sum().item()
            total_n += len(targets)
    return total_loss / total_n, total_correct / total_n


def train_model(model, approach, epochs, loss_fn, train_loader, cv_loader,
                verbose=True):
    """The article's training loop, corrected where it was buggy.

    Returns a history dict: per-epoch train/cv loss + accuracy, plus
    final summary metrics and elapsed wall time.
    """
    device = DEVICE
    model = model.to(device)

    optimizer = make_optimizer(approach, model)
    scheduler = make_scheduler(approach, optimizer)
    (train_acc_m, train_prec_m, train_rec_m), (cv_acc_m, cv_prec_m, cv_rec_m) \
        = fresh_metrics()

    history = {"train_loss": [], "train_acc": [], "cv_loss": [], "cv_acc": []}
    start = time.time()

    for epoch in range(epochs):
        model.train()
        epoch_train_loss, n_batches = 0.0, 0
        for inputs, targets in train_loader:
            inputs, targets = inputs.to(device), targets.to(device)
            targets = targets.long().squeeze(-1) if targets.dim() > 1 \
                else targets.long()

            # 1. forward pass -> raw logits
            logits = model(inputs)
            # 2. loss (CrossEntropyLoss on logits + class indices)
            loss = loss_fn(logits, targets)
            # 3. metrics from argmax predictions
            preds = logits.argmax(dim=1)
            train_acc_m.update(preds, targets)
            train_prec_m.update(preds, targets)
            train_rec_m.update(preds, targets)
            # 4-6. zero grad, backward, step
            optimizer.zero_grad()
            loss.backward()
            optimizer.step()

            epoch_train_loss += loss.item()   # accumulate, don't overwrite
            n_batches += 1

        # ---- CV evaluation once per epoch ----
        cv_loss, cv_acc = evaluate(model, cv_loader, loss_fn, device)
        model.train()

        train_acc = train_acc_m.compute().item()
        history["train_loss"].append(epoch_train_loss / n_batches)
        history["train_acc"].append(train_acc)
        history["cv_loss"].append(cv_loss)
        history["cv_acc"].append(cv_acc)

        if verbose:
            print(f"Epoch {epoch:2d} | "
                  f"train loss {history['train_loss'][-1]:.4f} "
                  f"acc {train_acc:.4f} | "
                  f"cv loss {cv_loss:.4f} acc {cv_acc:.4f}")

        (m.reset() for m in (train_acc_m, train_prec_m, train_rec_m))
        for m in (train_acc_m, train_prec_m, train_rec_m):
            m.reset()
        for m in (cv_acc_m, cv_prec_m, cv_rec_m):
            m.reset()

        if scheduler is not None:
            scheduler.step()

    elapsed = time.time() - start
    summary = {
        "train_acc": history["train_acc"][-1],
        "cv_acc": history["cv_acc"][-1],
        "train_time_s": elapsed,
    }
    return history, summary
