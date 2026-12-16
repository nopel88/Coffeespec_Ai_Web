
from ultralytics import YOLO

model = YOLO(r"C:\Users\Fransisca M K\Desktop\Novel\programing\coffee_beans_defect.v2i.yolov8\runs\detect\coffee_beans_yolov8n\weights\best.pt")

data_yaml = (r"C:\Users\Fransisca M K\Desktop\Novel\programing\coffee_beans_defect.v2i.yolov8\data.yaml")

# 3. Evaluasi menggunakan data test
metrics = model.val(
    data=data_yaml,
    split="test",
    imgsz=640,
    device="cpu",
    plots=True,
    project="runs/evaluation",
    name="coffee_test"
)

# 4. Mengambil hasil evaluasi
precision = metrics.box.mp
recall = metrics.box.mr
map50 = metrics.box.map50
map5095 = metrics.box.map

# 5. Menampilkan hasil
print("\n===== HASIL EVALUASI MODEL YOLOv8 =====")

print(f"Precision    : {precision:.4f} ({precision*100:.2f}%)")
print(f"Recall       : {recall:.4f} ({recall*100:.2f}%)")
print(f"mAP@50       : {map50:.4f} ({map50*100:.2f}%)")
print(f"mAP@50-95    : {map5095:.4f} ({map5095*100:.2f}%)")

print("======================================")