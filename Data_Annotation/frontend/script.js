const API_BASE_URL = '/api';
let currentImage = null;
let currentDetections = [];
let currentImageWidth = 0;
let currentImageHeight = 0;
let window_uploadedFilenames = [];

// DOM Elements
const uploadArea = document.getElementById('uploadArea');
const imageInput = document.getElementById('imageInput');
const batchUploadBtn = document.getElementById('batchUploadBtn');
const batchInput = document.getElementById('batchInput');
const canvas = document.getElementById('annotationCanvas');
const ctx = canvas.getContext('2d');
const detectionsList = document.getElementById('detectionsList');
const exportYoloBtn = document.getElementById('exportYoloBtn');
const exportCocoBtn = document.getElementById('exportCocoBtn');
const confidenceSlider = document.getElementById('confidenceSlider');
const confidenceValue = document.getElementById('confidenceValue');
const loadingSpinner = document.getElementById('loadingSpinner');
const objectCount = document.getElementById('objectCount');
const imageDims = document.getElementById('imageDims');
const createDatasetBtn = document.getElementById('createDatasetBtn');
const deviceStatus = document.getElementById('deviceStatus');

document.addEventListener('DOMContentLoaded', () => {
    initializeEventListeners();
    checkDeviceStatus();
});

function initializeEventListeners() {
    uploadArea.addEventListener('click', () => imageInput.click());
    uploadArea.addEventListener('dragover', handleDragOver);
    uploadArea.addEventListener('dragleave', handleDragLeave);
    uploadArea.addEventListener('drop', handleDrop);
    
    imageInput.addEventListener('change', handleImageUpload);
    
    batchUploadBtn.addEventListener('click', () => batchInput.click());
    batchInput.addEventListener('change', handleBatchUpload);
    
    exportYoloBtn.addEventListener('click', () => exportAnnotations('YOLO'));
    exportCocoBtn.addEventListener('click', () => exportAnnotations('COCO'));

    const getDescriptionBtn = document.getElementById('getDescriptionBtn');
    const validateBtn = document.getElementById('validateBtn');
    const suggestionsBtn = document.getElementById('suggestionsBtn');
    
    getDescriptionBtn.addEventListener('click', generateImageDescription);
    validateBtn.addEventListener('click', validateDetections);
    suggestionsBtn.addEventListener('click', getAnnotationSuggestions);
    
    confidenceSlider.addEventListener('input', (e) => {
        confidenceValue.textContent = e.target.value;
        if (currentImage) drawDetections();
    });
    
    createDatasetBtn.addEventListener('click', createDataset);
}

function handleDragOver(e) {
    e.preventDefault();
    uploadArea.classList.add('dragover');
}

function handleDragLeave(e) {
    e.preventDefault();
    uploadArea.classList.remove('dragover');
}

function handleDrop(e) {
    e.preventDefault();
    uploadArea.classList.remove('dragover');
    const files = e.dataTransfer.files;
    if (files.length > 0) {
        imageInput.files = files;
        handleImageUpload();
    }
}

async function handleImageUpload() {
    const file = imageInput.files[0];
    if (!file) return;
    
    showLoading(true);
    
    try {
        const formData = new FormData();
        formData.append('image', file);
        
        const response = await fetch(`${API_BASE_URL}/upload`, {
            method: 'POST',
            body: formData
        });
        
        const data = await response.json();
        
        if (!response.ok) {
            alert('Error: ' + data.error);
            return;
        }
        
        // Store for single image
        window.lastUploadedFilename = data.filename;
        window_uploadedFilenames = [{
            serverFilename: data.filename,
            detections: data.detections,
            width: data.image_width,
            height: data.image_height
        }];
        
        currentDetections = data.detections;
        currentImageWidth = data.image_width;
        currentImageHeight = data.image_height;
        
        const reader = new FileReader();
        reader.onload = (e) => {
            const img = new Image();
            img.onload = () => {
                currentImage = img;
                drawImage();
                drawDetections();
                updateDetectionsList();
                updateStats();
                enableExportButtons();
            };
            img.src = e.target.result;
        };
        reader.readAsDataURL(file);
        
    } catch (error) {
        alert('Error: ' + error.message);
    } finally {
        showLoading(false);
    }
}

async function handleBatchUpload() {
    const files = batchInput.files;
    if (files.length === 0) {
        alert('Select at least one image');
        return;
    }
    
    window_uploadedFilenames = [];
    showLoading(true);
    
    try {
        for (let i = 0; i < files.length; i++) {
            const file = files[i];
            
            const formData = new FormData();
            formData.append('image', file);
            
            try {
                const response = await fetch(`${API_BASE_URL}/upload`, {
                    method: 'POST',
                    body: formData
                });
                
                const data = await response.json();
                
                if (response.ok) {
                    window_uploadedFilenames.push({
                        serverFilename: data.filename,
                        detections: data.detections,
                        width: data.image_width,
                        height: data.image_height
                    });
                    
                    const reader = new FileReader();
                    reader.onload = (e) => {
                        const img = new Image();
                        img.onload = () => {
                            currentImage = img;
                            currentDetections = data.detections;
                            currentImageWidth = data.image_width;
                            currentImageHeight = data.image_height;
                            
                            drawImage();
                            drawDetections();
                            updateDetectionsList();
                            updateStats();
                            enableExportButtons();
                        };
                        img.src = e.target.result;
                    };
                    reader.readAsDataURL(file);
                    
                    await new Promise(resolve => setTimeout(resolve, 1500));
                }
            } catch (error) {
                console.error('Error processing ' + file.name + ':', error);
            }
        }
        
        alert(`✅ Batch upload complete!\n\nProcessed: ${window_uploadedFilenames.length} images`);
        
    } catch (error) {
        alert('Error: ' + error.message);
    } finally {
        showLoading(false);
        batchInput.value = '';
    }
}

function drawImage() {
    if (!currentImage) return;
    
    const containerWidth = canvas.parentElement.clientWidth - 30;
    const containerHeight = canvas.parentElement.clientHeight - 30;
    
    const scale = Math.min(
        containerWidth / currentImage.width,
        containerHeight / currentImage.height
    );
    
    canvas.width = currentImage.width * scale;
    canvas.height = currentImage.height * scale;
    
    ctx.drawImage(currentImage, 0, 0, canvas.width, canvas.height);
}

function drawDetections() {
    if (!currentImage) return;
    
    drawImage();
    
    const threshold = parseFloat(confidenceSlider.value);
    const scale = canvas.width / currentImage.width;
    
    const colors = [
        '#FF6B6B', '#4ECDC4', '#45B7D1', '#FFA07A', '#98D8C8',
        '#F7DC6F', '#BB8FCE', '#85C1E9', '#F8B88B', '#ABEBC6'
    ];
    
    currentDetections.forEach((detection, index) => {
        if (detection.confidence < threshold) return;
        
        const [x1, y1, x2, y2] = detection.bbox;
        const sx1 = x1 * scale;
        const sy1 = y1 * scale;
        const sx2 = x2 * scale;
        const sy2 = y2 * scale;
        
        const color = colors[detection.class_id % colors.length];
        
        ctx.strokeStyle = color;
        ctx.lineWidth = 2;
        ctx.strokeRect(sx1, sy1, sx2 - sx1, sy2 - sy1);
        
        const label = `${detection.class_name} ${(detection.confidence * 100).toFixed(1)}%`;
        ctx.font = 'bold 12px Arial';
        const textMetrics = ctx.measureText(label);
        const textHeight = 18;
        
        ctx.fillStyle = color;
        ctx.fillRect(sx1, sy1 - textHeight, textMetrics.width + 6, textHeight);
        
        ctx.fillStyle = '#ffffff';
        ctx.fillText(label, sx1 + 3, sy1 - 5);
    });
}

function updateDetectionsList() {
    const threshold = parseFloat(confidenceSlider.value);
    const filtered = currentDetections.filter(d => d.confidence >= threshold);
    
    if (filtered.length === 0) {
        detectionsList.innerHTML = '<p class="empty-message">No detections</p>';
        return;
    }
    
    detectionsList.innerHTML = filtered.map((d, i) => `
        <div class="detection-item">
            <div><strong>${d.class_name}</strong> (ID: ${d.class_id})</div>
            <span class="confidence">${(d.confidence * 100).toFixed(1)}%</span>
        </div>
    `).join('');
}

function updateStats() {
    const threshold = parseFloat(confidenceSlider.value);
    const filtered = currentDetections.filter(d => d.confidence >= threshold);
    
    objectCount.textContent = filtered.length;
    imageDims.textContent = `${currentImageWidth}×${currentImageHeight}`;
}

async function exportAnnotations(format) {
    const threshold = parseFloat(confidenceSlider.value);
    
    // Check if we have images
    if (!currentImage) {
        alert('❌ No image uploaded');
        return;
    }
    
    // ===== DETERMINE MODE =====
    let filesToExport = [];
    let isBatchMode = false;
    
    // Check if we're in batch mode (multiple images)
    if (window_uploadedFilenames && window_uploadedFilenames.length > 0) {
        filesToExport = window_uploadedFilenames;
        isBatchMode = window_uploadedFilenames.length > 1;
        console.log(`\n📤 Mode: ${isBatchMode ? 'BATCH' : 'SINGLE'} (${filesToExport.length} image/s)`);
    } else if (window.lastUploadedFilename) {
        // Fallback for regular single upload
        filesToExport = [{
            serverFilename: window.lastUploadedFilename,
            detections: currentDetections,
            width: currentImageWidth,
            height: currentImageHeight
        }];
        console.log(`\n📤 Mode: REGULAR SINGLE`);
    }
    
    if (filesToExport.length === 0) {
        alert('❌ No images uploaded');
        return;
    }
    
    const datasetName = document.getElementById('datasetName').value || '';
    
    console.log(`📋 Format: ${format}`);
    console.log(`📁 Dataset: ${datasetName || 'None'}`);
    console.log(`🖼️  Total files: ${filesToExport.length}\n`);
    
    showLoading(true);
    
    try {
        let successCount = 0;
        let failureCount = 0;
        let exportedFiles = [];
        let failedFiles = [];
        
        // ===== EXPORT EACH FILE =====
        for (let i = 0; i < filesToExport.length; i++) {
            const uploadInfo = filesToExport[i];
            const filename = uploadInfo.serverFilename;
            const detections = uploadInfo.detections || [];
            const width = uploadInfo.width || currentImageWidth;
            const height = uploadInfo.height || currentImageHeight;
            
            console.log(`\n⏳ Exporting ${i + 1}/${filesToExport.length}: ${filename}`);
            console.log(`   - Format: ${format}`);
            console.log(`   - Objects: ${detections.length}`);
            
            try {
                // Filter by confidence threshold
                const filtered = detections.filter(d => d.confidence >= threshold);
                console.log(`   - After threshold: ${filtered.length} objects`);
                
                // Send export request
                const response = await fetch(`${API_BASE_URL}/export/${filename}`, {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json'
                    },
                    body: JSON.stringify({
                        format: format,                    // YOLO or COCO
                        detections: filtered,              // All detections
                        image_width: width,
                        image_height: height,
                        dataset_name: datasetName          // Empty string or dataset name
                    })
                });
                
                const data = await response.json();
                
                if (!response.ok) {
                    console.log(`   ✗ Failed: ${data.error}`);
                    failureCount++;
                    failedFiles.push(filename);
                } else {
                    console.log(`   ✓ Success: ${data.filename}`);
                    exportedFiles.push({
                        original: filename,
                        exported: data.filename
                    });
                    successCount++;
                }
                
                // Delay between requests (prevents server overload)
                await new Promise(resolve => setTimeout(resolve, 500));
                
            } catch (error) {
                console.error(`   ✗ Error: ${error.message}`);
                failureCount++;
                failedFiles.push(filename);
            }
        }
        
        // ===== SHOW RESULTS =====
        showLoading(false);
        
        let message = `✅ EXPORT COMPLETE\n\n`;
        message += `📋 Format: ${format.toUpperCase()}\n`;
        message += `📊 Results:\n`;
        message += `  ✓ Success: ${successCount}/${filesToExport.length}\n`;
        
        if (failureCount > 0) {
            message += `  ✗ Failed: ${failureCount}\n\n`;
        } else {
            message += `\n`;
        }
        
        if (datasetName) {
            message += `📁 Location: data/annotations/${datasetName}/\n\n`;
        } else {
            message += `📁 Location: data/annotations/\n\n`;
        }
        
        message += `📝 Exported Files:\n`;
        exportedFiles.forEach((file, idx) => {
            message += `${idx + 1}. ${file.exported}\n`;
        });
        
        if (failedFiles.length > 0) {
            message += `\n❌ Failed Files:\n`;
            failedFiles.forEach((file, idx) => {
                message += `${idx + 1}. ${file}\n`;
            });
        }
        
        alert(message);
        
        console.log(`\n${'='.repeat(60)}`);
        console.log(`✓ Export completed: ${successCount}/${filesToExport.length} images`);
        console.log(`${'='.repeat(60)}\n`);
        
    } catch (error) {
        showLoading(false);
        console.error('Export error:', error);
        alert(`❌ Export Error: ${error.message}`);
    }
}



async function createDataset() {
    const datasetName = document.getElementById('datasetName').value || 'my_dataset';
    
    if (!currentImage) {
        alert('❌ Upload images first');
        return;
    }
    
    if (window_uploadedFilenames.length === 0) {
        alert('❌ No images to export');
        return;
    }
    
    showLoading(true);
    
    try {
        console.log(`\n${'='.repeat(60)}`);
        console.log(`Creating dataset: ${datasetName}`);
        console.log(`Total images: ${window_uploadedFilenames.length}`);
        console.log(`${'='.repeat(60)}\n`);
        
        const threshold = parseFloat(confidenceSlider.value);
        let successCount = 0;
        let failureCount = 0;
        let exportedFiles = [];
        
        // Export each image - WAIT for each one
        for (let i = 0; i < window_uploadedFilenames.length; i++) {
            const uploadInfo = window_uploadedFilenames[i];
            const filename = uploadInfo.serverFilename;
            
            console.log(`\nExporting ${i + 1}/${window_uploadedFilenames.length}: ${filename}`);
            
            try {
                const filtered = uploadInfo.detections.filter(d => d.confidence >= threshold);
                
                console.log(`  - Detections: ${filtered.length}`);
                console.log(`  - Dimensions: ${uploadInfo.width} x ${uploadInfo.height}`);
                
                // Wait for export to complete
                const exportResponse = await fetch(`${API_BASE_URL}/export/${filename}`, {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json'
                    },
                    body: JSON.stringify({
                        format: 'COCO',
                        detections: filtered,
                        image_width: uploadInfo.width,
                        image_height: uploadInfo.height,
                        dataset_name: datasetName
                    })
                });
                
                const exportData = await exportResponse.json();
                
                if (exportResponse.ok) {
                    console.log(`  ✓ Exported successfully`);
                    exportedFiles.push({
                        filename: filename,
                        objects: filtered.length
                    });
                    successCount++;
                } else {
                    console.log(`  ✗ Failed: ${exportData.error}`);
                    failureCount++;
                }
                
                // Small delay between exports
                await new Promise(resolve => setTimeout(resolve, 500));
                
            } catch (error) {
                console.error(`  ✗ Error exporting ${filename}:`, error);
                failureCount++;
            }
        }
        
        // Create dataset folder structure
        console.log(`\nCreating dataset folder...`);
        
        const createResponse = await fetch(`${API_BASE_URL}/dataset/create`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({
                name: datasetName,
                format: 'COCO'
            })
        });
        
        const createData = await createResponse.json();
        
        if (createResponse.ok) {
            console.log(`✓ Dataset folder created\n`);
            
            // Show results
            let filesList = exportedFiles.map((f, i) => 
                `${i + 1}. ${f.filename} (${f.objects} objects)`
            ).join('\n');
            
            const successMsg = 
                `✅ DATASET CREATED: ${datasetName}\n\n` +
                `📊 Export Summary:\n` +
                `✓ Successful: ${successCount}/${window_uploadedFilenames.length}\n` +
                `✗ Failed: ${failureCount}\n\n` +
                `📁 Location: data/annotations/${datasetName}/\n\n` +
                `📝 Exported Files:\n${filesList}\n\n` +
                `📂 Folder Structure:\n` +
                `├── images/ (${successCount} images)\n` +
                `├── annotations/ (${successCount} JSON files)\n` +
                `└── obj.names`;
            
            showDatasetSuccess(successMsg);
            
            console.log(`${'='.repeat(60)}`);
            console.log(`✅ Dataset creation completed!`);
            console.log(`Exported: ${successCount} images\n`);
            
            // Clear after success
            window_uploadedFilenames = [];
            window.lastUploadedFilename = null;
        } else {
            alert(`❌ Dataset creation failed: ${createData.error}`);
            console.log(`✗ Failed: ${createData.error}\n`);
        }
        
    } catch (error) {
        console.error('Error:', error);
        alert(`❌ Error: ${error.message}`);
    } finally {
        showLoading(false);
    }
}


function checkDeviceStatus() {
    fetch(`${API_BASE_URL}/stats`)
        .then(r => r.json())
        .then(data => {
            deviceStatus.textContent = `Device: ${data.device}`;
            deviceStatus.style.color = data.device === 'GPU' ? '#2ecc71' : '#f39c12';
        })
        .catch(e => {
            deviceStatus.textContent = 'Device: Offline';
        });
}

function showLoading(show) {
    loadingSpinner.style.display = show ? 'flex' : 'none';
}

function enableExportButtons() {
    exportYoloBtn.disabled = false;
    exportCocoBtn.disabled = false;
    createDatasetBtn.disabled = false;
    enableGenAIButtons()
}

function showDatasetSuccess(msg) {
    const status = document.querySelector('.dataset-status');
    status.className = 'dataset-status success';
    status.textContent = msg;
}

window.addEventListener('resize', () => {
    if (currentImage) drawDetections();
});

// GenAI Functions
async function generateImageDescription() {
    // Determine which images to process
    let filesToProcess = [];
    
    if (window_uploadedFilenames && window_uploadedFilenames.length > 0) {
        // Batch mode - process ALL
        filesToProcess = window_uploadedFilenames;
    } else if (window.lastUploadedFilename) {
        // Single mode
        filesToProcess = [{
            serverFilename: window.lastUploadedFilename,
            width: currentImageWidth,
            height: currentImageHeight
        }];
    }
    
    if (filesToProcess.length === 0) {
        alert('Upload image first');
        return;
    }
    
    const isBatch = filesToProcess.length > 1;
    
    showGenAILoading(`🤖 Generating descriptions for ${filesToProcess.length} image(s)...`);
    
    try {
        let results = [];
        
        for (let i = 0; i < filesToProcess.length; i++) {
            const file = filesToProcess[i];
            const filename = file.serverFilename;
            
            console.log(`Processing ${i + 1}/${filesToProcess.length}: ${filename}`);
            
            try {
                const response = await fetch(`${API_BASE_URL}/genai/description/${filename}`);
                const data = await response.json();
                
                if (response.ok) {
                    results.push({
                        file: filename,
                        description: data.description
                    });
                } else {
                    results.push({
                        file: filename,
                        description: `❌ Error: ${data.error}`
                    });
                }
            } catch (error) {
                results.push({
                    file: filename,
                    description: `❌ Error: ${error.message}`
                });
            }
            
            // Small delay between requests
            await new Promise(resolve => setTimeout(resolve, 500));
        }
        
        // Format output
        let output = `🤖 IMAGE DESCRIPTIONS:\n\n`;
        results.forEach((result, idx) => {
            output += `${idx + 1}. ${result.file}\n`;
            output += `${result.description}\n\n`;
        });
        
        showGenAISuccess(output);
        console.log(`✓ Processed ${results.length} images`);
        
    } catch (error) {
        showGenAIError('Error: ' + error.message);
    }
}

async function validateDetections() {
    if (!currentImage || currentDetections.length === 0) {
        alert('No detections to validate');
        return;
    }
    
    let filesToProcess = [];
    
    if (window_uploadedFilenames && window_uploadedFilenames.length > 0) {
        filesToProcess = window_uploadedFilenames;
    } else if (window.lastUploadedFilename) {
        filesToProcess = [{
            serverFilename: window.lastUploadedFilename,
            detections: currentDetections
        }];
    }
    
    if (filesToProcess.length === 0) {
        alert('No images to validate');
        return;
    }
    
    showGenAILoading(`✓ Validating detections for ${filesToProcess.length} image(s)...`);
    
    try {
        let results = [];
        
        for (let i = 0; i < filesToProcess.length; i++) {
            const file = filesToProcess[i];
            const filename = file.serverFilename;
            const detections = file.detections || currentDetections;
            
            console.log(`Validating ${i + 1}/${filesToProcess.length}: ${filename}`);
            
            try {
                const response = await fetch(`${API_BASE_URL}/genai/validate/${filename}`, {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ detections: detections })
                });
                
                const data = await response.json();
                
                if (response.ok) {
                    results.push({
                        file: filename,
                        validation: data.validation
                    });
                } else {
                    results.push({
                        file: filename,
                        validation: `❌ Error: ${data.error}`
                    });
                }
            } catch (error) {
                results.push({
                    file: filename,
                    validation: `❌ Error: ${error.message}`
                });
            }
            
            await new Promise(resolve => setTimeout(resolve, 500));
        }
        
        // Format output
        let output = `✓ VALIDATION RESULTS:\n\n`;
        results.forEach((result, idx) => {
            output += `${idx + 1}. ${result.file}\n`;
            output += `${result.validation}\n\n`;
        });
        
        showGenAISuccess(output);
        console.log(`✓ Validated ${results.length} images`);
        
    } catch (error) {
        showGenAIError('Error: ' + error.message);
    }
}

async function getAnnotationSuggestions() {
    let filesToProcess = [];
    
    if (window_uploadedFilenames && window_uploadedFilenames.length > 0) {
        filesToProcess = window_uploadedFilenames;
    } else if (window.lastUploadedFilename) {
        filesToProcess = [{
            serverFilename: window.lastUploadedFilename
        }];
    }
    
    if (filesToProcess.length === 0) {
        alert('Upload image first');
        return;
    }
    
    showGenAILoading(`💡 Generating suggestions for ${filesToProcess.length} image(s)...`);
    
    try {
        let results = [];
        
        for (let i = 0; i < filesToProcess.length; i++) {
            const file = filesToProcess[i];
            const filename = file.serverFilename;
            
            console.log(`Generating suggestions ${i + 1}/${filesToProcess.length}: ${filename}`);
            
            try {
                const response = await fetch(`${API_BASE_URL}/genai/suggestions/${filename}`);
                const data = await response.json();
                
                if (response.ok) {
                    results.push({
                        file: filename,
                        suggestions: data.suggestions
                    });
                } else {
                    results.push({
                        file: filename,
                        suggestions: `❌ Error: ${data.error}`
                    });
                }
            } catch (error) {
                results.push({
                    file: filename,
                    suggestions: `❌ Error: ${error.message}`
                });
            }
            
            await new Promise(resolve => setTimeout(resolve, 500));
        }
        
        // Format output
        let output = `💡 ANNOTATION SUGGESTIONS:\n\n`;
        results.forEach((result, idx) => {
            output += `${idx + 1}. ${result.file}\n`;
            output += `${result.suggestions}\n\n`;
        });
        
        showGenAISuccess(output);
        console.log(`✓ Generated suggestions for ${results.length} images`);
        
    } catch (error) {
        showGenAIError('Error: ' + error.message);
    }
}

// Helper functions (same as before)
function showGenAILoading(msg) {
    const status = document.getElementById('genaiStatus');
    status.className = 'genai-status loading';
    status.textContent = msg;
}

function showGenAISuccess(msg) {
    const status = document.getElementById('genaiStatus');
    status.className = 'genai-status success';
    status.textContent = msg;
}

function showGenAIError(msg) {
    const status = document.getElementById('genaiStatus');
    status.className = 'genai-status error';
    status.textContent = `❌ ${msg}`;
}

function enableGenAIButtons() {
    document.getElementById('getDescriptionBtn').disabled = false;
    document.getElementById('validateBtn').disabled = false;
    document.getElementById('suggestionsBtn').disabled = false;
}
