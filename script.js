class CellTrackerApp {
    constructor() {
        this.totalFrames = 0;
        this.currentFrame = 0;
        this.isProcessing = false;
        this.previewTimeout = null;
        this.currentEditElement = null;
        this.currentEditSlider = null;
        
        this.initializeElements();
        this.attachEventListeners();
        this.setupDirectInput();
    }
    
    initializeElements() {
        // DOM要素の取得
        this.videoInput = document.getElementById('videoInput');
        this.uploadBtn = document.getElementById('uploadBtn');
        this.uploadStatus = document.getElementById('uploadStatus');
        
        this.controlSection = document.getElementById('controlSection');
        this.displaySection = document.getElementById('displaySection');
        this.exportSection = document.getElementById('exportSection');
        
        // ラジオボタン
        this.processingMethodRadios = document.querySelectorAll('input[name="processingMethod"]');
        
        // パラメータ要素
        this.blurKernel = document.getElementById('blurKernel');
        this.threshold = document.getElementById('threshold');
        this.gaussianKernel = document.getElementById('gaussianKernel');
        this.laplacianKernel = document.getElementById('laplacianKernel');
        this.laplacianThreshold = document.getElementById('laplacianThreshold');
        this.minArea = document.getElementById('minArea');
        this.maxArea = document.getElementById('maxArea');
        this.maxAspectRatio = document.getElementById('maxAspectRatio');
        this.morphKernel = document.getElementById('morphKernel');
        this.morphIter = document.getElementById('morphIter');
        
        this.frameSlider = document.getElementById('frameSlider');
        this.processBtn = document.getElementById('processBtn');
        this.exportBtn = document.getElementById('exportBtn');
        
        this.originalImage = document.getElementById('originalImage');
        this.binaryImage = document.getElementById('binaryImage');
        this.overlayImage = document.getElementById('overlayImage');
        this.cellInfo = document.getElementById('cellInfo');
        this.exportStatus = document.getElementById('exportStatus');
        
        // 値表示要素
        this.blurValue = document.getElementById('blurValue');
        this.thresholdValue = document.getElementById('thresholdValue');
        this.gaussianValue = document.getElementById('gaussianValue');
        this.laplacianKernelValue = document.getElementById('laplacianKernelValue');
        this.laplacianThresholdValue = document.getElementById('laplacianThresholdValue');
        this.minAreaValue = document.getElementById('minAreaValue');
        this.maxAreaValue = document.getElementById('maxAreaValue');
        this.maxAspectRatioValue = document.getElementById('maxAspectRatioValue');
        this.morphValue = document.getElementById('morphValue');
        this.morphIterValue = document.getElementById('morphIterValue');
        this.frameValue = document.getElementById('frameValue');
        
        // タイトル要素
        this.binaryImageTitle = document.getElementById('binaryImageTitle');
        
        // モーダル要素
        this.modal = document.getElementById('inputModal');
        this.modalClose = document.querySelector('.close');
        this.inputLabel = document.getElementById('inputLabel');
        this.directInput = document.getElementById('directInput');
        this.applyBtn = document.getElementById('applyBtn');
        this.cancelBtn = document.getElementById('cancelBtn');
    }
    
    attachEventListeners() {
        // ファイル選択
        this.videoInput.addEventListener('change', () => {
            this.uploadBtn.disabled = !this.videoInput.files[0];
        });
        
        // アップロード
        this.uploadBtn.addEventListener('click', () => this.uploadVideo());
        
        // 処理方法変更
        this.processingMethodRadios.forEach(radio => {
            radio.addEventListener('change', () => {
                this.toggleParameterGroups();
                this.schedulePreview();
            });
        });
        
        // パラメータ変更（リアルタイムプレビュー付き）
        this.blurKernel.addEventListener('input', (e) => {
            this.blurValue.textContent = e.target.value;
            this.schedulePreview();
        });
        
        this.threshold.addEventListener('input', (e) => {
            this.thresholdValue.textContent = e.target.value;
            this.schedulePreview();
        });
        
        this.gaussianKernel.addEventListener('input', (e) => {
            this.gaussianValue.textContent = e.target.value;
            this.schedulePreview();
        });
        
        this.laplacianKernel.addEventListener('input', (e) => {
            this.laplacianKernelValue.textContent = e.target.value;
            this.schedulePreview();
        });
        
        this.laplacianThreshold.addEventListener('input', (e) => {
            this.laplacianThresholdValue.textContent = e.target.value;
            this.schedulePreview();
        });
        
        this.minArea.addEventListener('input', (e) => {
            this.minAreaValue.textContent = e.target.value;
            this.schedulePreview();
        });
        
        this.maxArea.addEventListener('input', (e) => {
            this.maxAreaValue.textContent = e.target.value;
            this.schedulePreview();
        });
        
        this.maxAspectRatio.addEventListener('input', (e) => {
            this.maxAspectRatioValue.textContent = e.target.value;
            this.schedulePreview();
        });
        
        this.morphKernel.addEventListener('input', (e) => {
            this.morphValue.textContent = e.target.value;
            this.schedulePreview();
        });
        
        this.morphIter.addEventListener('input', (e) => {
            this.morphIterValue.textContent = e.target.value;
            this.schedulePreview();
        });
        
        this.frameSlider.addEventListener('input', (e) => {
            this.currentFrame = parseInt(e.target.value);
            this.frameValue.textContent = `${this.currentFrame} / ${this.totalFrames - 1}`;
            this.schedulePreview();
        });
        
        // 処理実行
        this.processBtn.addEventListener('click', () => this.processFrame());
        
        // エクスポート
        this.exportBtn.addEventListener('click', () => this.exportVideo());
    }
    
    setupDirectInput() {
        // 編集可能な値にダブルクリックイベントを追加
        const editableValues = document.querySelectorAll('.editable-value');
        editableValues.forEach(element => {
            element.addEventListener('dblclick', (e) => {
                this.openDirectInput(e.target);
            });
        });
        
        // モーダルイベント
        this.modalClose.addEventListener('click', () => {
            this.closeModal();
        });
        
        this.cancelBtn.addEventListener('click', () => {
            this.closeModal();
        });
        
        this.applyBtn.addEventListener('click', () => {
            this.applyDirectInput();
        });
        
        // モーダル外クリックで閉じる
        this.modal.addEventListener('click', (e) => {
            if (e.target === this.modal) {
                this.closeModal();
            }
        });
        
        // Enterキーで適用
        this.directInput.addEventListener('keydown', (e) => {
            if (e.key === 'Enter') {
                this.applyDirectInput();
            } else if (e.key === 'Escape') {
                this.closeModal();
            }
        });
    }
    
    openDirectInput(element) {
        this.currentEditElement = element;
        this.currentEditSlider = this.getSliderForValue(element);
        
        if (!this.currentEditSlider) return;
        
        // ラベル設定
        const label = this.currentEditSlider.previousElementSibling.textContent;
        this.inputLabel.textContent = label;
        
        // 現在値設定
        this.directInput.value = element.textContent;
        
        // 入力範囲制限
        this.directInput.min = this.currentEditSlider.min;
        this.directInput.max = this.currentEditSlider.max;
        this.directInput.step = this.currentEditSlider.step || 1;
        
        // モーダル表示
        this.modal.style.display = 'block';
        this.directInput.focus();
        this.directInput.select();
    }
    
    getSliderForValue(valueElement) {
        const sliderMap = {
            'blurValue': this.blurKernel,
            'thresholdValue': this.threshold,
            'gaussianValue': this.gaussianKernel,
            'laplacianKernelValue': this.laplacianKernel,
            'laplacianThresholdValue': this.laplacianThreshold,
            'minAreaValue': this.minArea,
            'maxAreaValue': this.maxArea,
            'maxAspectRatioValue': this.maxAspectRatio,
            'morphValue': this.morphKernel,
            'morphIterValue': this.morphIter
        };
        
        return sliderMap[valueElement.id];
    }
    
    applyDirectInput() {
        if (!this.currentEditElement || !this.currentEditSlider) return;
        
        const value = parseFloat(this.directInput.value);
        const min = parseFloat(this.currentEditSlider.min);
        const max = parseFloat(this.currentEditSlider.max);
        
        // 範囲チェック
        if (isNaN(value) || value < min || value > max) {
            alert(`値は${min}から${max}の間で入力してください。`);
            return;
        }
        
        // スライダーと表示値を更新
        this.currentEditSlider.value = value;
        this.currentEditElement.textContent = value;
        
        // プレビュー更新
        this.schedulePreview();
        
        this.closeModal();
    }
    
    closeModal() {
        this.modal.style.display = 'none';
        this.currentEditElement = null;
        this.currentEditSlider = null;
    }
    
    toggleParameterGroups() {
        const selectedMethod = document.querySelector('input[name="processingMethod"]:checked').value;
        
        // パラメータグループの表示切替
        const thresholdParams = document.querySelectorAll('.threshold-param');
        const laplacianParams = document.querySelectorAll('.laplacian-param');
        
        if (selectedMethod === 'threshold') {
            thresholdParams.forEach(elem => elem.style.display = 'flex');
            laplacianParams.forEach(elem => elem.style.display = 'none');
            this.binaryImageTitle.textContent = '二値化画像（リアルタイム）';
        } else {
            thresholdParams.forEach(elem => elem.style.display = 'none');
            laplacianParams.forEach(elem => elem.style.display = 'flex');
            this.binaryImageTitle.textContent = 'ラプラシアン処理結果（リアルタイム）';
        }
    }
    
    schedulePreview() {
        if (this.totalFrames === 0) return;
        
        if (this.previewTimeout) {
            clearTimeout(this.previewTimeout);
        }
        
        this.previewTimeout = setTimeout(() => {
            this.updatePreview();
        }, 200);
    }
    
    async updatePreview() {
        if (this.totalFrames === 0) return;
        
        const params = this.getCurrentParams();
        
        try {
            const response = await fetch('/preview_frame', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify({
                    frame_num: this.currentFrame,
                    params: params
                })
            });
            
            const result = await response.json();
            
            if (result.original_frame && result.binary_frame) {
                this.originalImage.src = `data:image/jpeg;base64,${result.original_frame}`;
                this.binaryImage.src = `data:image/jpeg;base64,${result.binary_frame}`;
            }
        } catch (error) {
            console.error('プレビューエラー:', error);
        }
    }
    
    getCurrentParams() {
        const selectedMethod = document.querySelector('input[name="processingMethod"]:checked').value;
        
        const params = {
            processing_method: selectedMethod,
            min_area: parseInt(this.minArea.value),
            max_area: parseInt(this.maxArea.value),
            max_aspect_ratio: parseFloat(this.maxAspectRatio.value),
            morphology_kernel: parseInt(this.morphKernel.value),
            morphology_iterations: parseInt(this.morphIter.value)
        };
        
        if (selectedMethod === 'threshold') {
            params.blur_kernel = parseInt(this.blurKernel.value);
            params.threshold_value = parseInt(this.threshold.value);
        } else {
            params.gaussian_kernel = parseInt(this.gaussianKernel.value);
            params.laplacian_kernel = parseInt(this.laplacianKernel.value);
            params.laplacian_threshold = parseInt(this.laplacianThreshold.value);
        }
        
        return params;
    }
    
    async uploadVideo() {
        const file = this.videoInput.files[0];
        if (!file) return;
        
        const formData = new FormData();
        formData.append('video', file);
        
        this.showStatus(this.uploadStatus, 'アップロード中...', 'info');
        this.uploadBtn.disabled = true;
        
        try {
            const response = await fetch('/upload', {
                method: 'POST',
                body: formData
            });
            
            const result = await response.json();
            
            if (result.success) {
                this.totalFrames = result.total_frames;
                this.frameSlider.max = this.totalFrames - 1;
                this.frameValue.textContent = `0 / ${this.totalFrames - 1}`;
                
                this.showStatus(this.uploadStatus, 
                    `アップロード完了 (${this.totalFrames}フレーム)`, 'success');
                
                this.controlSection.style.display = 'block';
                this.displaySection.style.display = 'block';
                
                // パラメータグループの初期表示設定
                this.toggleParameterGroups();
                
                // 初期プレビューを表示
                await this.updatePreview();
                
            } else {
                this.showStatus(this.uploadStatus, result.error, 'error');
            }
        } catch (error) {
            this.showStatus(this.uploadStatus, 'アップロードエラー', 'error');
        } finally {
            this.uploadBtn.disabled = false;
        }
    }
    
    async processFrame() {
        if (this.isProcessing) return;
        
        this.isProcessing = true;
        this.processBtn.disabled = true;
        this.processBtn.textContent = '処理中...';
        
        const params = this.getCurrentParams();
        
        try {
            const response = await fetch('/process_frame', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify({
                    frame_num: this.currentFrame,
                    params: params
                })
            });
            
            const result = await response.json();
            
            if (result.overlay_frame) {
                this.overlayImage.src = `data:image/jpeg;base64,${result.overlay_frame}`;
                
                const method = params.processing_method === 'threshold' ? '閾値処理' : 'ラプラシアン・ガウシアンフィルター';
                this.cellInfo.textContent = 
                    `検出された細胞数: ${result.cell_count}\n` +
                    `フレーム: ${this.currentFrame}\n` +
                    `処理方法: ${method}\n` +
                    `処理パラメータ更新済み`;
                
                this.exportBtn.disabled = false;
            }
        } catch (error) {
            console.error('処理エラー:', error);
        } finally {
            this.isProcessing = false;
            this.processBtn.disabled = false;
            this.processBtn.textContent = '処理実行';
        }
    }
    
    async exportVideo() {
        this.exportBtn.disabled = true;
        this.exportBtn.textContent = 'エクスポート中...';
        this.exportSection.style.display = 'block';
        this.showStatus(this.exportStatus, '動画エクスポート中...', 'info');
        
        try {
            const response = await fetch('/export_video', {
                method: 'POST'
            });
            
            const result = await response.json();
            
            if (result.success) {
                this.showStatus(this.exportStatus, 
                    `エクスポート完了: ${result.filename}`, 'success');
                
                const downloadLink = document.createElement('a');
                downloadLink.href = `/download/${result.filename}`;
                downloadLink.textContent = 'ダウンロード';
                downloadLink.style.marginLeft = '10px';
                downloadLink.style.color = '#007bff';
                downloadLink.style.textDecoration = 'none';
                
                this.exportStatus.appendChild(downloadLink);
            } else {
                this.showStatus(this.exportStatus, result.error, 'error');
            }
        } catch (error) {
            this.showStatus(this.exportStatus, 'エクスポートエラー', 'error');
        } finally {
            this.exportBtn.disabled = false;
            this.exportBtn.textContent = '動画エクスポート';
        }
    }
    
    showStatus(element, message, type) {
        element.textContent = message;
        element.className = `status-${type}`;
    }
}

// アプリケーション初期化
document.addEventListener('DOMContentLoaded', () => {
    new CellTrackerApp();
});
