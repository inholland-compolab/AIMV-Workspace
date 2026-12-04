from ultralytics import YOLO
# Identify Backbone/Neck/Head sections from the .yaml found on GitHub:
# https://github.com/ultralytics/yolov5/blob/master/models/yolov5s.yaml
# https://github.com/ultralytics/ultralytics/blob/main/ultralytics/cfg/models/11/yolo11.yaml

# model_pt = 'yolo11s.pt'
model_pt = 'runs/detect/test2/weights/best.pt'
model = YOLO(model_pt)
# frozen_layers = 0

def print_model_layers():
    model_items = enumerate(dict(model.model._modules.items())['model'])
    for idx, layer in model_items:
        print(f"({idx}): {layer.__class__.__name__}")

def print_frozen_layers():
    for idx, (name, param) in enumerate(model.model.named_parameters()):
        if not param.requires_grad:
            print(f"{idx} FROZEN: {name}")
        else:
            print(f"{idx} {name}")

if __name__ == '__main__':
    print_model_layers()
    input(f"\n\n Press enter to print currently Frozen Layers of {model_pt}:\n")
    print_frozen_layers()

    # # Train on custom dataset
    # model.train(data='custom.yaml', epochs=100, imgsz=640)