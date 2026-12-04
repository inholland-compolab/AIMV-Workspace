"""Model factory — article section 5.

build_model(approach) can reproduce the article's architecture exactly
AND every variant the experiments notebook compares:

  softmax="in_model"   -> the article: ... LazyLinear(10) -> Softmax(dim=1)
  softmax="raw_logits" -> corrected best practice: stop at LazyLinear(10);
                          CrossEntropyLoss applies log-softmax internally
  batchnorm=True/False -> with / without BatchNorm2d(16)
"""
import torch
import torch.nn as nn


def article_model():
    """The article's exact model (§5): 31,818 parameters.

    ZEROPAD2D -> CONV2D -> BATCHNORM -> RELU -> MaxPool2D -> FLATTEN
    -> LazyLinear -> Softmax
    """
    return build_model({"softmax": "in_model", "batchnorm": True})


def build_model(approach: dict) -> nn.Sequential:
    """Assemble the CNN from the approach dict.

    Recognized keys: softmax ("raw_logits" | "in_model"),
    batchnorm (bool). Everything else is fixed to the article's design.
    """
    softmax = approach.get("softmax", "raw_logits")
    use_bn = approach.get("batchnorm", True)

    layers = [
        nn.ZeroPad2d(2),
        nn.Conv2d(1, 16, 5, 1),
    ]
    if use_bn:
        layers.append(nn.BatchNorm2d(16))
    layers += [
        nn.ReLU(),
        nn.MaxPool2d(2),
        nn.Flatten(),
        nn.LazyLinear(out_features=10),
    ]
    if softmax == "in_model":
        layers.append(nn.Softmax(dim=1))
    return nn.Sequential(*layers)


def count_parameters(model: nn.Module) -> int:
    """Total trainable parameters. Safe with LazyLinear: runs a dummy
    forward pass first so the lazy layer materializes its weights.
    The dummy input is created on whatever device the model lives on."""
    if any(isinstance(p, nn.UninitializedParameter) for p in model.parameters()):
        try:
            device = next(model.parameters()).device
        except StopIteration:
            device = "cpu"
        model(torch.zeros(1, 1, 28, 28, device=device))
    return sum(p.numel() for p in model.parameters() if p.requires_grad)
