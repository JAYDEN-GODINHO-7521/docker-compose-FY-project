import os
from flask import Flask, request, redirect, url_for, render_template
from werkzeug.utils import secure_filename
from dockloaderv2 import docloader
# Configuration
UPLOAD_FOLDER = os.getcwd() + '/data/' 
ALLOWED_EXTENSIONS = {'pdf'}

app = Flask(__name__)
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER

# Helper function to check file extension
def allowed_file(filename):
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS


@app.route('/upload', methods=['POST'])
def upload_file():
    # 1. Check if the POST request has the file part
    if 'file' not in request.files:
        return 'No file part', 400

    file = request.files['file']

    # 2. If the user does not select a file, the browser submits an empty part without a filename
    if file.filename == '':
        return 'No selected file', 400

    # 3. Process the file if it exists and is allowed
    if file and allowed_file(file.filename):
        # Secure the filename to prevent security issues (e.g., directory traversal)
        filename = secure_filename(file.filename)

        # Save the file to the configured upload folder
        file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))

        docloader()

        os.remove(os.path.join(app.config['UPLOAD_FOLDER'], filename))

        return redirect(url_for('uploaded_file', filename=filename))
    
    return 'File type not allowed', 400

# (Optional) Route to display a success message
@app.route('/uploads/<filename>')
def uploaded_file(filename):
    return f'File "{filename}" successfully uploaded!'


if __name__ == '__main__':
    # Make sure the upload folder exists before running
    os.makedirs(UPLOAD_FOLDER, exist_ok=True)
    app.run(debug=True)