from ultralytics import YOLO
from ultralytics.utils.plotting import plot_results
import cv2


yolo_model = "yolo11s.pt"
frozen = 0  # state which layers to freeze
data_yaml = "papi_data.yaml"
cfg_yaml = "papi_cfg.yaml"
output_name = "test_gpu"


if __name__ == '__main__':
    model = YOLO(yolo_model)
    model.train(data=data_yaml, cfg=cfg_yaml, epochs=5, batch=4, name=output_name, freeze=frozen)

    # Plot results from a specific training run directory
    results_csv = f"runs/detect/{output_name}/results.csv"
    plot_results(results_csv)  # This will generate 'results.png' in the same directory