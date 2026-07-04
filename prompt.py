import os

# ==========================================
# 1. CORE CONFIGURATION (Do not touch usually)
# ==========================================
IGNORE_DIRS = {
    '.git', '.idea', '.vscode', 'venv', 'env', '.venv',
    '__pycache__', 'node_modules', 'build', 'dist', 'outputs',
    'tests', 'test', '__tests__', '.pytest_cache'
}

IGNORE_FILES = {
    '.env', 'package-lock.json', 'poetry.lock', 'yarn.lock', 'pnpm-lock.yaml'
}

# ==========================================
# 2. YOUR APP DATA CONFIGURATION (Edit These!)
# ==========================================
# Add the names of the folders where your experiments/journals are saved.
USER_DATA_DIRS = {
    'data', 'experiments', 'uploads', 'media', 'journal_entries', 'db'
}

# Add the file extensions that store your data. 
# (This catches data files even if they aren't in the folders above)
IGNORE_EXTENSIONS = {
    '.svg', '.csv', '.log', '.min.js', '.min.css',
    '.sqlite', '.sqlite3', '.db', '.json', '.pdf' # Added database & output formats
}

MAX_FILE_SIZE_KB = 100 

# Combine the core ignore list with your custom data directories
ALL_IGNORED_DIRS = IGNORE_DIRS.union(USER_DATA_DIRS)

# ==========================================
# 3. BUNDLER LOGIC
# ==========================================
def is_text_file(filepath):
    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            f.read(1024)
        return True
    except UnicodeDecodeError:
        return False

def generate_tree(root_dir):
    tree_lines = []
    tree_lines.append("=" * 50)
    tree_lines.append("PROJECT STRUCTURE")
    tree_lines.append("=" * 50 + "\n")

    for root, dirs, files in os.walk(root_dir):
        dirs[:] = [d for d in dirs if d not in ALL_IGNORED_DIRS]

        level = root.replace(root_dir, '').count(os.sep)
        indent = ' ' * 4 * level
        folder_name = os.path.basename(root) or "ROOT"
        
        tree_lines.append(f"{indent}📂 {folder_name}/")
        
        sub_indent = ' ' * 4 * (level + 1)
        for f in files:
            if f in IGNORE_FILES or f.startswith('test_') or f.endswith('_test.py'):
                continue
            if any(f.endswith(ext) for ext in IGNORE_EXTENSIONS):
                continue
                
            tree_lines.append(f"{sub_indent}📄 {f}")
                
    return "\n".join(tree_lines) + "\n\n"

def bundle_project(root_dir, output_filename):
    output_path = os.path.join(root_dir, output_filename)
    
    IGNORE_FILES.add(output_filename)
    IGNORE_FILES.add(os.path.basename(__file__)) 

    total_files = 0
    total_lines = 0
    skipped_files = 0 

    with open(output_path, 'w', encoding='utf-8') as outfile:
        outfile.write(generate_tree(root_dir))
        
        outfile.write("=" * 50 + "\n")
        outfile.write("FILE CONTENTS\n")
        outfile.write("=" * 50 + "\n\n")

        for root, dirs, files in os.walk(root_dir):
            dirs[:] = [d for d in dirs if d not in ALL_IGNORED_DIRS]

            for file in files:
                if file in IGNORE_FILES or file.startswith('test_') or file.endswith('_test.py'):
                    continue
                
                if any(file.endswith(ext) for ext in IGNORE_EXTENSIONS):
                    continue

                file_path = os.path.join(root, file)
                
                file_size_kb = os.path.getsize(file_path) / 1024
                if file_size_kb > MAX_FILE_SIZE_KB:
                    print(f"⚠️ Skipping oversized file: {file} ({file_size_kb:.1f} KB)")
                    skipped_files += 1
                    continue

                if not is_text_file(file_path):
                    continue

                relative_path = os.path.relpath(file_path, root_dir)
                
                try:
                    with open(file_path, 'r', encoding='utf-8', errors='replace') as infile:
                        content = infile.read()
                        
                        outfile.write(f"{'#' * 60}\n")
                        outfile.write(f"FILE: {relative_path}\n")
                        outfile.write(f"{'#' * 60}\n\n")
                        outfile.write(content)
                        outfile.write("\n\n")
                        
                        total_files += 1
                        total_lines += content.count('\n')
                        print(f"✅ Added: {relative_path}")
                        
                except Exception as e:
                    print(f"❌ Failed to read {relative_path}: {e}")

    print("\n" + "=" * 40)
    print("🎉 BUNDLING COMPLETE")
    print(f"📄 Output File   : {output_path}")
    print(f"📁 Files Merged  : {total_files}")
    print(f"⏭️ Files Skipped : {skipped_files} (Oversized)")
    print(f"📏 Total Lines   : {total_lines}")
    print("=" * 40)

if __name__ == "__main__":
    bundle_project(".", "full_code_bundle.txt")