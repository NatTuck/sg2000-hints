You are right to steer the search away from generic "TPU" queries—the Cvitek TPU is a distinct, embedded NPU IP block, and the internal name **`bm1822`** is indeed nearly unusable for web searches due to pollution from unrelated materials science and finance results. The actionable documentation and SDK ecosystem is organized under the **CV180x/CV181x/CV18xx** family and the **SG200x** SoC line.

Here is the practical documentation landscape and the confirmed capabilities for that device.

### 🎯 Confirmed Capabilities (SG2000 / bm1822 NPU)

The NPU is an in-house Cvitek design integrated into the SG2000, and its performance is well-documented in the context of the SoC.

*   **Compute Performance:** The SG2000’s TPU delivers **≈0.5 TOPS under INT8** operations. (For context, the closely related SG2002 variant reaches 1 TOPS INT8.)
*   **Data Path:** It features a **specially designed TPU scheduling engine** intended to provide high-bandwidth data flow to the tensor processing cores.
*   **Supported Frameworks (via toolchain):** The platform is designed to accept models from **Caffe, PyTorch, ONNX, MXNet, and TensorFlow (Lite)**.
*   **Precision Support:** While INT8 is the headline metric, at least one source for the SG2000 series notes support for **BF16** as well.

### 📚 Core Documentation & SDK Components

The software stack is split between the **SG200X SoC SDK** (for the board) and the **TPU-specific toolchain** (for model deployment).

**1. SG200x Software Developer's Manual (Primary Integration Doc)**
This is the central manual for the SoC, and it explicitly lists the TPU-related libraries you will work with:
*   **`cviruntime`**: The runtime library released as an SDK for developing TPU applications.
*   **`cvikernel`**: A library for TPU instruction generation (assembly layer).
*   **`cvibuilder`**: The library for defining the `cvimodel` file format.
*   **`cvimath`**: A mathematical operations library.

*   **Access Point:** [sophgo-doc/SG200X/Software_Developers_Manual on GitHub](https://github.com/sophgo/sophgo-doc/blob/main/SG200X/Software_Developers_Manual/SG200x_Software_Developer's_Manual_en.md)

**2. TDL SDK (Turnkey Deep Learning SDK) Development Guide**
The TDL SDK is the high-level application layer. It is the fastest way to use the TPU for common vision tasks without building a model pipeline from scratch. The official guide lists integrated algorithms including:
*   Motion detection, face recognition, face tracking, semantic segmentation, and license plate recognition.

*   **Access Point (PDF):** [TDL_SDK_Software_Development_Guide](https://doc.sophgo.com/cvitek-develop-docs/master/docs_latest_release/CV180x_CV181x/zh/01.software/TPU/TDL_SDK_Software_Development_Guide/build/TDLSDKSoftwareDevelopmentGuide_zh.pdf)

**3. TPU-MLIR (Model Compiler)**
This is the compiler that converts your trained models (ONNX, PyTorch, etc.) into the **`.cvimodel`** format that the `cviruntime` can execute on the bm1822 NPU.
*   **Function:** It provides the complete toolchain to transform pretrained networks into `cvimodel` (or `bmodel`) files. The project is developed by SOPHGO, the parent entity of Cvitek.
*   **Access Points:**
    *   [TPU-MLIR GitHub Repository](https://github.com/Kilmu-dev/tpu-mlir)
    *   [TPU-MLIR Official Documentation (tpumlir.org)](https://tpumlir.org)

**4. "CVITEK TPU SDK Development Guide" (The Elusive Core Guide)**
You will see references to a document titled **《CVITEK TPU SDK开发指南》** (CVITEK TPU SDK Development Guide). This contains the lowest-level details on operator support and SDK usage. It is not available via a standard web URL; it is distributed through an **SFTP server** listed in a Sophon developer forum thread.
*   **SFTP Details (as listed on the forum):** `sftp://218.17.249.213`, user `cvitek_mlir_2023`. The directory contains documents, the `tpu-mlir` tool, and the board runtime packages (`cvitek_tpu_sdk_cv18xx...tar.gz`).

### 💡 Practical Starting Points

*   **For Board Bring-up & Low-Level API:** Use the **SG200x Software Developer's Manual** (GitHub link above) and look for the `cviruntime`/`cvikernel` sections.
*   **For a Quick Vision Demo:** The **TDL SDK Development Guide (PDF)** is the most direct path. It walks through compiling and running models like YOLOv5/v8.
*   **For Custom Models:** You must use **TPU-MLIR**. The GitHub repo and `tpumlir.org` docs cover the conversion flow from ONNX/PyTorch to `cvimodel`.
*   **Pre-built Runtime SDK:** The **Milk-V organization** mirrors a usable TPU SDK for SG200X on GitHub: [`milkv-duo/tpu-sdk-sg200x`](https://github.com/milkv-duo/tpu-sdk-sg200x). This can serve as a practical reference for header files and sample code structure.

In short, while `bm1822` as a search term is a dead end, the device is fully supported through the **SG200x / CV18xx** ecosystem. The key is to follow the chain: **SG200x SDK** (for the board) → **TPU-MLIR** (to compile your model to `cvimodel`) → **TDL SDK** (to run higher-level algorithms on the NPU).
