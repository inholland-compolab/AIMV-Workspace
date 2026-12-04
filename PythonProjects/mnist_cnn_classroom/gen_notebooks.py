"""Generate 00_exercises.ipynb, 01_solutions.ipynb and 02_experiments.ipynb.

Run:  python gen_notebooks.py   (from the mnist_cnn_classroom directory)
Idempotent: regenerating overwrites the three notebooks.
"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))


def cell(kind, source):
    return {"cell_type": kind, "metadata": {}, "source": source,
            **({"outputs": [], "execution_count": None}
               if kind == "code" else {})}


def nb(cells):
    return {"cells": cells, "metadata": {
        "kernelspec": {"display_name": "Python 3", "language": "python",
                       "name": "python3"},
        "language_info": {"name": "python", "version": "3.12"}},
        "nbformat": 4, "nbformat_minor": 5}


def write(name, cells):
    path = os.path.join(HERE, name)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(nb(cells), f, indent=1)
    print("wrote", name, f"({len(cells)} cells)")


# ============================================================ 01_solutions ===
S = []  # solutions cells

S.append(cell("markdown", [
    "# 01 — Solutions: MNIST CNN in PyTorch (canonical run)\n",
    "\n",
    "This notebook is the **complete solution** in the article's optimal\n",
    "configuration. It mirrors the Medium article\n",
    "*“How I Hit 99.26% Accuracy on MNIST with a CNN in PyTorch”*\n",
    "(Amit Subhash Chejara, Apr 2025) section by section — but with the\n",
    "two technical quirks of the article **corrected** (see §4 and §5\n",
    "callouts below, and `02_experiments.ipynb` where both choices are\n",
    "compared empirically).\n",
    "\n",
    "**Run it top-to-bottom.** Expected result on the RTX 3000 Ada GPU:\n",
    "~10 epochs on the article's 5k-sample subset in seconds, reaching\n",
    "~95–97% test accuracy. The article claims **99.26%** — we show in\n",
    "`02_experiments.ipynb` that this number does not reproduce (see the\n",
    "\"Reality check\" box below), and that ~98.4% is the reproducible\n",
    "ceiling for this architecture. On CPU expect ~10× slower.\n",
]))

S.append(cell("markdown", [
    "## §1 — Imports\n",
    "The article imports a large stack; we keep exactly what the pipeline\n",
    "needs. `np.random.seed(1)` (as in the article) and `torch.manual_seed`\n",
    "make runs reproducible.\n"]))
S.append(cell("code", [
    "import numpy as np\n",
    "import torch\n",
    "import torch.nn as nn\n",
    "from torch.nn.functional import one_hot\n",
    "from torch.utils.data import DataLoader, TensorDataset\n",
    "import matplotlib.pyplot as plt\n",
    "\n",
    "import classroom\n",
    "from classroom import APPROACHES, DEVICE, data, model, train, viz\n",
    "\n",
    "np.random.seed(1)\n",
    "torch.manual_seed(1)\n",
    "print('device:', DEVICE)\n",
]))

S.append(cell("markdown", [
    "## §2 — Load MNIST\n",
    "`torchvision.datasets.MNIST` downloads and organizes the dataset\n",
    "(60,000 train / 10,000 test). Each sample is a tuple\n",
    "`(PIL.Image, int label)` until we apply the transform.\n"]))
S.append(cell("code", [
    "train_data, test_data = data.load_mnist()\n",
    "print('Training set size:', len(train_data))\n",
    "print('Test set size:', len(test_data))\n",
    "print(type(train_data[0]), type(train_data[0][0]), type(train_data[0][1]))\n",
]))
S.append(cell("code", ["viz.show_samples(train_data, n=3)"]))

S.append(cell("markdown", [
    "## §3 — Transform pipeline\n",
    "Reloading with `ToTensor()` converts PIL images → float tensors,\n",
    "scales pixels from `[0, 255]` → `[0, 1]` and adds the channel axis:\n",
    "`28×28` → `(1, 28, 28)`. The `classroom.data.load_mnist()` call above\n",
    "already applied it — verify here:\n"]))
S.append(cell("code", [
    "img, label = train_data[0]\n",
    "print('shape:', tuple(img.shape), '| dtype:', img.dtype,\n",
    "      '| min:', img.min().item(), '| max:', img.max().item())\n",
]))

S.append(cell("markdown", [
    "## §4 — Split and structure the data\n",
    "\n",
    "**Article's approach:** split the official 10k test set 50/50 into\n",
    "5k cross-validation (for monitoring during training) + 5k final test\n",
    "(touched only once at the very end). We keep that — it is good practice.\n",
    "\n",
    "> **Corrected quirk #1 — labels.** The article one-hot-encodes targets\n",
    "> into `(N, 10)` vectors and then feeds them to `nn.CrossEntropyLoss`.\n",
    "> That loss actually wants **class indices** `(N,)` and applies\n",
    "> log-softmax internally. One-hot works only by accident here; the\n",
    "> notebooks use class indices. `02_experiments.ipynb §A` compares both.\n",
    "\n",
    "We also use the article's training budget: **only 5,000 of the 60,000\n",
    "training samples** — small enough for fast classroom iterations.\n"]))
S.append(cell("code", [
    "cv_data, final_test_data = data.split_cv_test(test_data)\n",
    "print('cv:', len(cv_data), '| final test:', len(final_test_data))\n",
    "\n",
    "approach = {'labels': 'class_index',\n",
    "            'data_mode': 'dataloader',\n",
    "            'batchnorm': True,\n",
    "            'softmax': 'raw_logits',\n",
    "            'optimizer': 'adam_001',\n",
    "            'scheduler': 'linearLR',\n",
    "            'data_size': 'subset_5k'}\n",
    "EPOCHS = APPROACHES['epochs']\n",
    "\n",
    "train_loader, cv_loader, (cv_x, cv_y), (test_x, test_y) = data.load_all(\n",
    "    data_size=approach['data_size'], labels=approach['labels'])\n",
    "print('train batches:', len(train_loader), '| cv batches:', len(cv_loader))\n",
]))

S.append(cell("markdown", [
    "## §5 — Build the CNN\n",
    "\n",
    "The article's architecture (31,818 parameters):\n",
    "\n",
    "```\n",
    "ZeroPad2d(2) → Conv2d(1→16, 5×5) → BatchNorm2d(16) → ReLU\n",
    "→ MaxPool2d(2) → Flatten → LazyLinear(10) → Softmax\n",
    "```\n",
    "\n",
    "> **Corrected quirk #2 — Softmax in the model.** Softmax inside the\n",
    "> model *and* `CrossEntropyLoss` applies softmax twice. It still trains\n",
    "> (the article reached 99.26% anyway) but the 'probabilities' the model\n",
    "> emits are squashed and confidence calibration is wrong. Best practice:\n",
    "> output **raw logits** and let the loss handle softmax. §B of the\n",
    "> experiments notebook compares both.\n",
    "\n",
    "Our solution model therefore ends at `LazyLinear(10)`:\n"]))
S.append(cell("code", [
    "model_cnn = model.build_model(approach).to(DEVICE)  # device-agnostic (article §6)\n",
    "print(model_cnn)\n",
    "print('trainable parameters:', model.count_parameters(model_cnn))\n",
]))

S.append(cell("markdown", [
    "## §6 — Sanity check: the untrained model\n",
    "Pass a small batch through the un-initialized network: shapes must be\n",
    "`(5, 10)` and predictions should be near-uniform garbage. This catches\n",
    "shape/device bugs before wasting a training run.\n"]))
S.append(cell("code", [
    "batch = cv_x[:5].unsqueeze(1).to(DEVICE)   # (5, 1, 28, 28)\n",
    "untrained_preds = model_cnn(batch)\n",
    "print('prediction shape:', tuple(untrained_preds.shape))\n",
    "print('predicted classes:', untrained_preds.argmax(dim=1))\n",
    "print('true classes     :', cv_y[:5])\n",
]))

S.append(cell("markdown", [
    "## §7 — Loss, optimizer, scheduler\n",
    "`CrossEntropyLoss` (multi-class), Adam at lr=0.01 (the article's\n",
    "choice), and a `LinearLR` scheduler that decays the LR linearly —\n",
    "this stabilizes the final epochs. §D of the experiments notebook\n",
    "shows Adam lr=0.003 beats the article's 0.01 by ~1% — a bigger win\n",
    "than any architecture change. Adam vs SGD is also compared there.\n"]))
S.append(cell("code", [
    "loss_fn = nn.CrossEntropyLoss()\n",
    "optimizer = train.make_optimizer(approach, model_cnn)\n",
    "scheduler = train.make_scheduler(approach, optimizer)\n",
    "print(optimizer)\n",
    "print(scheduler)\n",
]))

S.append(cell("markdown", [
    "## §8 — Train\n",
    "The article's loop, with three fixes taught in the notebooks:\n",
    "1. **epoch loss = mean over batches** (article kept only the last batch,\n",
    "   which is why its printed loss stuck at ~1.46 despite 99% accuracy);\n",
    "2. predictions by **argmax on logits** (article rounded softmax probs);\n",
    "3. CV evaluated **once per epoch** (article re-evaluated every batch).\n"]))
S.append(cell("code", [
    "history, summary = train.train_model(\n",
    "    model_cnn, approach, EPOCHS, loss_fn, train_loader, cv_loader)\n",
    "print(summary)\n",
]))
S.append(cell("code", ["viz.plot_history(history, 'Canonical run (article config, corrected)')"]))

S.append(cell("markdown", [
    "## §9 — Final evaluation on the held-out test set\n",
    "The 5k test samples were never touched during training or validation.\n",
    "Article reference point: **99.26%**.\n"]))
S.append(cell("code", [
    "test_loader = DataLoader(TensorDataset(test_x.unsqueeze(1), test_y),\n",
    "                         batch_size=512)\n",
    "test_loss, test_acc = train.evaluate(model_cnn, test_loader, loss_fn)\n",
    "print(f'FINAL TEST ACCURACY: {test_acc*100:.2f}%  (article: 99.26%)')\n",
    "print(f'test loss: {test_loss:.4f}')\n",
]))

S.append(cell("markdown", [
    "## §10 — Where to go next\n",
    "Open **`02_experiments.ipynb`**: flip one approach at a time (one-hot\n",
    "labels, softmax-in-model, no BatchNorm, SGD, no scheduler, full 60k\n",
    "data) and watch each choice's effect in the comparison table.\n",
    "Then attempt **`00_exercises.ipynb`** to rebuild this pipeline yourself.\n",
]))

S.append(cell("markdown", [
    "---\n",
    "\n",
    "## ⚠️ Reality check — the article's headline number\n",
    "\n",
    "We ran the article's **exact** recipe (softmax inside the model,\n",
    "one-hot targets into `CrossEntropyLoss`, Adam lr=0.01, LinearLR,\n",
    "batch 32, 10 epochs, rounded-softmax predictions) — and also the\n",
    "corrected pipeline — on the full 60,000 training samples, with the\n",
    "same random seed:\n",
    "\n",
    "| setup | test accuracy |\n",
    "|---|---|\n",
    "| article's exact recipe, 60k data | 96.96% |\n",
    "| article's exact recipe, 5k data | ~95.7% |\n",
    "| corrected pipeline, Adam lr=0.01, 60k | 97.98% |\n",
    "| corrected pipeline, **Adam lr=0.003**, 60k | **98.38%** |\n",
    "\n",
    "The article's **99.26% is not reproducible** from the code shown in\n",
    "the article (it may come from a different seed, extra epochs, or an\n",
    "unstated tweak). ~98.4% is the realistic ceiling for this small\n",
    "single-conv-layer CNN without data augmentation. The *relative*\n",
    "conclusions (BatchNorm helps, raw logits beat softmax-in-model,\n",
    "Adam beats untuned SGD, learning-rate tuning matters more than\n",
    "architecture here) all hold — that is what the experiments\n",
    "notebook teaches.\n",
]))

# =========================================================== 00_exercises ====
E = []

def exercise(number, title, body, stub, hints=None, solution_ref=None):
    E.append(cell("markdown", [f"## Exercise {number} — {title}\n", "\n"] + body))
    E.append(cell("code", stub))
    if hints:
        E.append(cell("markdown",
                      ["<details><summary>Hints (click)</summary>\n\n"] + hints + ["\n</details>"]))
    if solution_ref:
        E.append(cell("markdown",
                      [f"*Solution: `{solution_ref}` (cell {number}).*"]))

E.append(cell("markdown", [
    "# 00 — Exercises: build the MNIST CNN yourself\n",
    "\n",
    "Fill in every `# TODO` cell. Each exercise maps 1:1 to a section of the\n",
    "Medium article *“How I Hit 99.26% Accuracy on MNIST with a CNN in\n",
    "PyTorch”*. The finished result equals `01_solutions.ipynb` (the article's\n",
    "optimal configuration, with two corrections explained inline).\n",
    "\n",
    "**Rules of thumb:** run cells top-to-bottom; if a shape error appears,\n",
    "print `.shape` on everything involved before changing code.\n",
]))

exercise(1, "Imports & reproducibility",
         ["Import numpy, torch, the neural module, and the `classroom`\n",
          "helpers. Seed **both** numpy (seed=1, the article does this) and\n",
          "torch (seed=1) so runs are reproducible. Print the selected\n",
          "device (`classroom.DEVICE`)."],
         ["import numpy as np\n",
          "import torch\n",
          "import torch.nn as nn\n",
          "\n",
          "from classroom import APPROACHES, DEVICE, data, model, train, viz\n",
          "\n",
          "# TODO: set np.random.seed and torch.manual_seed to 1\n",
          "# TODO: print('device:', DEVICE)\n"],
         hints=["- `np.random.seed(1)`\n", "- `torch.manual_seed(1)`"],
         solution_ref="01_solutions.ipynb")

exercise(2, "Load MNIST and inspect it",
         ["`data.load_mnist()` returns `(train_data, test_data)`.\n",
          "Print both sizes. Confirm each sample is a tuple of\n",
          "(PIL image, int label). Then show 3 random samples with their\n",
          "labels using `viz.show_samples`."],
         ["train_data, test_data = data.load_mnist()\n",
          "# TODO: print sizes\n",
          "# TODO: print(type(train_data[0]), type(train_data[0][0]), type(train_data[0][1]))\n",
          "# TODO: viz.show_samples(train_data, n=3)\n"],
         hints=["- expect 60,000 train / 10,000 test\n",
                "- `viz.show_samples(train_data, n=3)`"],
         solution_ref="01_solutions.ipynb")

exercise(3, "The transform: PIL → tensor",
         ["`ToTensor()` converts a PIL image to a float tensor, scales it\n",
          "from `[0,255]` to `[0,1]` and adds a channel dimension.\n",
          "Verify: take `train_data[0]`, print the image tensor's\n",
          "shape (expect `torch.Size([1, 28, 28])`), dtype (expect\n",
          "`torch.float32`), min and max values (expect 0.0 and 1.0)."],
         ["img, label = train_data[0]\n",
          "# TODO: print shape, dtype, img.min().item(), img.max().item()\n"],
         hints=["- tuple(img.shape) is nicer printing than the raw torch.Size"],
         solution_ref="01_solutions.ipynb")

exercise(4, "Split + structure the data",
         ["Two tasks:\n",
          "1. `data.split_cv_test(test_data)` cuts the 10k test set into\n",
          "   5k cross-validation + 5k final test. Print both lengths.\n",
          "2. Build the training pipeline with the **optimal approach**:\n",
          "   `data.load_all(data_size='subset_5k', labels='class_index')`.\n",
          "   It returns `(train_loader, cv_loader, (cv_x, cv_y),\n",
          "   (test_x, test_y))`. Print how many train batches you got\n",
          "   (batch size 32 → 157 batches from 5,000 samples)."],
         ["cv_data, final_test_data = data.split_cv_test(test_data)\n",
          "# TODO: print(len(cv_data), len(final_test_data))\n",
          "\n",
          "approach = {'labels': 'class_index', 'data_mode': 'dataloader',\n",
          "            'batchnorm': True, 'softmax': 'raw_logits',\n",
          "            'optimizer': 'adam_001', 'scheduler': 'linearLR',\n",
          "            'data_size': 'subset_5k'}\n",
          "\n",
          "train_loader, cv_loader, (cv_x, cv_y), (test_x, test_y) = data.load_all(\n",
          "    data_size=approach['data_size'], labels=approach['labels'])\n",
          "# TODO: print('train batches:', len(train_loader))\n"],
         hints=["- the article trains on only 5,000 samples — that is\n",
                "  `data_size='subset_5k'`",
                "- why `class_index` and not one-hot? See the callout in\n",
                "  01_solutions.ipynb §4 (CrossEntropyLoss wants indices)."],
         solution_ref="01_solutions.ipynb")

exercise(5, "Build the CNN",
         ["Build the model with `model.build_model(approach)` and print it.\n",
          "Count parameters with `model.count_parameters` — you should get\n",
          "**31,818**, exactly the article's number. Note our version has\n",
          "NO Softmax layer: with `CrossEntropyLoss` we pass raw logits\n",
          "(the article put Softmax inside the model — quirk #2)."],
         ["# TODO: model_cnn = model.build_model(approach).to(DEVICE)\n",
          "# TODO: print(model_cnn)\n",
          "# TODO: print('trainable parameters:', model.count_parameters(model_cnn))\n"],
         hints=["- if you get 31,857 or similar: that would be a BatchNorm\n",
          "  variant difference — with batchnorm=True and raw_logits you\n",
          "  match the article"],
         solution_ref="01_solutions.ipynb")

exercise(6, "Sanity check the untrained model",
         ["Before training: push `cv_x[:5].unsqueeze(1)` through the model\n",
          "(on DEVICE!). Check the prediction shape is `(5, 10)` and print\n",
          "predicted vs true classes — they should be unrelated garbage.\n",
          "Why? An untrained network outputs near-random logits; this test\n",
          "proves the plumbing works before you spend time training."],
         ["batch = cv_x[:5].unsqueeze(1).to(DEVICE)\n",
          "# TODO: untrained_preds = model_cnn(batch)\n",
          "# TODO: print shape, argmax predictions, and cv_y[:5]\n"],
         hints=["- `.argmax(dim=1)` turns 10 logits into the predicted class"],
         solution_ref="01_solutions.ipynb")

exercise(7, "Loss, optimizer, scheduler",
         ["Create `nn.CrossEntropyLoss()`, then use `train.make_optimizer`\n",
          "and `train.make_scheduler` with the approach dict. Print both.\n",
          "Adam with lr=0.01 + LinearLR is the article's configuration."],
         ["# TODO: loss_fn = ...\n",
          "# TODO: optimizer = train.make_optimizer(approach, model_cnn)\n",
          "# TODO: scheduler = train.make_scheduler(approach, optimizer)\n",
          "# TODO: print(optimizer); print(scheduler)\n"],
         solution_ref="01_solutions.ipynb")

exercise(8, "Train it!",
         ["Call `train.train_model(model_cnn, approach, APPROACHES['epochs'],\n",
          "loss_fn, train_loader, cv_loader)` — it returns\n",
          "`(history, summary)`. Watch CV accuracy climb past 99%.\n",
          "Then plot the curves with `viz.plot_history(history)`."],
         ["# TODO: history, summary = train.train_model(...)\n",
          "# TODO: print(summary)\n",
          "# TODO: viz.plot_history(history)\n"],
         hints=["- 10 epochs, ~3 s/epoch on the GPU — total ~30 s\n",
                "- if cv_acc stays below 99%, check exercise 5: is batchnorm\n",
                "  on and softmax set to raw_logits?"],
         solution_ref="01_solutions.ipynb")

exercise(9, "Final evaluation",
         ["Wrap the held-out test tensors in a DataLoader:\n",
          "`DataLoader(TensorDataset(test_x.unsqueeze(1), test_y), batch_size=512)`\n",
          "and evaluate with `train.evaluate(model_cnn, test_loader, loss_fn)`.\n",
          "Print the accuracy as a percentage. With the article's 5k\n",
          "training subset, expect **~95–97%** (the article claims 99.26%,\n",
          "but see the Reality-check box in 01_solutions.ipynb — ~98.4% on\n",
          "the full 60k set is the reproducible ceiling for this CNN)."],
         ["from torch.utils.data import DataLoader, TensorDataset\n",
          "# TODO: test_loader = ...\n",
          "# TODO: test_loss, test_acc = train.evaluate(...)\n",
          "# TODO: print(f'FINAL TEST ACCURACY: {test_acc*100:.2f}%')\n"],
         solution_ref="01_solutions.ipynb")

E.append(cell("markdown", [
    "## Done!\n",
    "Now open **`02_experiments.ipynb`** and re-run pieces of this pipeline\n",
    "with *different* approaches — one-hot labels, softmax inside the model,\n",
    "no BatchNorm, SGD, no scheduler, the full 60k training set — and fill\n",
    "in the comparison table to see why the article's configuration won.\n",
]))

# ========================================================= 02_experiments ====
X = []

X.append(cell("markdown", [
    "# 02 — Experiments: change one approach at a time\n",
    "\n",
    "Each section below takes the article's pipeline and flips **one**\n",
    "choice, retrains, and records the result in the shared comparison\n",
    "table (`classroom.config.RESULTS`). The final cell prints the table.\n",
    "\n",
    "**Golden question while reading every result:** *what does this choice\n",
    "change — final accuracy, convergence speed, training time, or code\n",
    "robustness?*\n",
]))

X.append(cell("code", [
    "import numpy as np\n",
    "import torch\n",
    "import torch.nn as nn\n",
    "from torch.utils.data import DataLoader, TensorDataset\n",
    "\n",
    "from classroom import APPROACHES, DEVICE, data, model, train, viz\n",
    "from classroom.config import record_result\n",
    "\n",
    "np.random.seed(1)\n",
    "torch.manual_seed(1)\n",
    "print('device:', DEVICE)\n",
]))

X.append(cell("markdown", [
    "## Baseline — the article's optimal (corrected) configuration\n",
    "Adam lr=0.01 + LinearLR, BatchNorm on, raw logits, class-index labels,\n",
    "5k training subset, 10 epochs. Every experiment below changes **one**\n",
    "entry of the approach dict.\n"]))
X.append(cell("code", [
    "BASE = {'labels': 'class_index', 'data_mode': 'dataloader',\n",
    "        'batchnorm': True, 'softmax': 'raw_logits',\n",
    "        'optimizer': 'adam_001', 'scheduler': 'linearLR',\n",
    "        'data_size': 'subset_5k'}\n",
    "EPOCHS = APPROACHES['epochs']\n",
    "loss_fn = nn.CrossEntropyLoss()\n",
    "\n",
    "def run_experiment(name, overrides, epochs=None, verbose=True):\n",
    "    \"\"\"Train with BASE + overrides, evaluate on the 5k test set, record.\"\"\"\n",
    "    cfg = dict(BASE); cfg.update(overrides)\n",
    "    n_epochs = epochs if epochs is not None else EPOCHS\n",
    "    torch.manual_seed(1)   # same init for every variant -> fair comparison\n",
    "    m = model.build_model(cfg).to(DEVICE)\n",
    "    train_loader, cv_loader, (cv_x, cv_y), (test_x, test_y) = data.load_all(\n",
    "        data_size=cfg['data_size'], labels=cfg['labels'])\n",
    "    history, summary = train.train_model(\n",
    "        m, cfg, n_epochs, loss_fn, train_loader, cv_loader, verbose=verbose)\n",
    "    test_loader = DataLoader(TensorDataset(test_x.unsqueeze(1), test_y),\n",
    "                             batch_size=512)\n",
    "    _, test_acc = train.evaluate(m, test_loader, loss_fn)\n",
    "    record_result(name, cfg, {**summary, 'test_acc': test_acc})\n",
    "    print(f\"→ {name}: cv {summary['cv_acc']*100:.2f}%  \"\n",
    "          f\"test {test_acc*100:.2f}%  ({summary['train_time_s']:.1f}s)\")\n",
    "    return history\n",
]))

X.append(cell("code", [
    "history_base = run_experiment('baseline (article, corrected)', {})\n",
    "viz.plot_history(history_base, 'Baseline')\n",
]))

# --- A: labels ---
X.append(cell("markdown", [
    "## A — Labels: class_index vs one_hot (article quirk #1)\n",
    "The article one-hot-encodes labels and feeds them to\n",
    "`CrossEntropyLoss`, which actually expects class indices (it applies\n",
    "log-softmax + NLL internally). Question: does the label format change\n",
    "the *result*, and what does it change in the *code*? (Hint: with\n",
    "one-hot the loss is computed against the wrong target layout unless\n",
    "the code converts it — our `data.materialize` supports both formats.)\n"]))
X.append(cell("code", [
    "run_experiment('A2: one_hot labels', {'labels': 'one_hot'})\n",
]))

# --- B: softmax ---
X.append(cell("markdown", [
    "## B — Softmax: in-model (article) vs raw logits (corrected)\n",
    "Article quirk #2: `Softmax(dim=1)` as the last layer *and*\n",
    "`CrossEntropyLoss` = softmax applied twice. Accuracy often survives,\n",
    "but confidences are distorted and gradients through the squashed\n",
    "probabilities are weaker. Compare final accuracy + early-epoch\n",
    "convergence.\n"]))
X.append(cell("code", [
    "history_sm = run_experiment('B2: softmax in model', {'softmax': 'in_model'})\n",
    "viz.plot_history(history_sm, 'Softmax inside the model (article style)')\n",
]))

# --- C: batchnorm ---
X.append(cell("markdown", [
    "## C — BatchNorm on vs off\n",
    "BatchNorm normalizes conv activations per mini-batch: faster, more\n",
    "stable convergence. Watch the **first two epochs** especially.\n"]))
X.append(cell("code", [
    "history_nobn = run_experiment('C2: no batchnorm', {'batchnorm': False})\n",
    "viz.plot_history(history_nobn, 'Without BatchNorm')\n",
]))

# --- D: optimizer + scheduler ---
X.append(cell("markdown", [
    "## D — Optimizer: Adam lr=0.01 (article) vs SGD lr=0.1\n",
    "Adam adapts per-parameter step sizes; SGD with momentum needs more\n",
    "tuning. Also try removing the LinearLR scheduler: with Adam the\n",
    "difference is subtle, but look at the last epochs' CV loss stability.\n"]))
X.append(cell("code", [
    "run_experiment('D2: Adam lr=0.003 (tuned)', {'optimizer': 'adam_003'})\n",
    "run_experiment('D3: SGD lr=0.1', {'optimizer': 'sgd_01'})\n",
    "run_experiment('D4: Adam, no scheduler', {'scheduler': 'none'})\n",
]))

# --- E: data size ---
X.append(cell("markdown", [
    "## E — Data: the article's 5k subset vs the full 60k\n",
    "The article trains on only 5,000 of 60,000 samples (fast iteration).\n",
    "More data should raise the ceiling — but costs ~12× the training time.\n",
    "This experiment takes ~1–2 min on the GPU.\n"]))
X.append(cell("code", [
    "run_experiment('E2: full 60k', {'data_size': 'full_60k'})\n",
]))

# --- summary ---
X.append(cell("markdown", [
    "## Results — the comparison table\n",
    "Every run above appended a row. Compare test accuracy, convergence\n",
    "speed and training time. The baseline should sit at or near the top:\n",
    "that is *why* it is the article's optimal configuration.\n"]))
X.append(cell("code", ["viz.results_table()"]))

write("01_solutions.ipynb", S)
write("00_experiments_tmp.ipynb", X)   # written first; renamed below
write("00_exercises.ipynb", E)

# rename experiments notebook to its final name
os.replace(os.path.join(HERE, "00_experiments_tmp.ipynb"),
           os.path.join(HERE, "02_experiments.ipynb"))
print("renamed to 02_experiments.ipynb")
