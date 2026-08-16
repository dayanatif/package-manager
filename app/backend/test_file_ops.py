import os
import sys
import unittest

# Adjust paths to import backend modules
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from backend.config import Config
# Force config settings for test
Config.ROOT_PATH = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'shared_files'))
Config.DISPLAY_PATH_PREFIX = '/home/user/documents'

from backend.file_operations import (
    resolve_path,
    to_display_path,
    list_directory,
    get_file_info,
    create_folder,
    delete_items,
    rename_item,
    compress_items,
    extract_archive
)

class TestFileOperations(unittest.TestCase):
    
    def test_resolve_path_success(self):
        # Resolve root
        p = resolve_path("")
        self.assertEqual(p, Config.ROOT_PATH)
        
        # Resolve subfolder
        p2 = resolve_path("projects/Project-A")
        self.assertEqual(p2, os.path.join(Config.ROOT_PATH, "projects", "Project-A"))

    def test_resolve_path_traversal_prevention(self):
        with self.assertRaises(ValueError):
            resolve_path("../")
            
        with self.assertRaises(ValueError):
            resolve_path("projects/../../")

    def test_to_display_path(self):
        real_p = os.path.join(Config.ROOT_PATH, "projects", "Project-A")
        disp_p = to_display_path(real_p)
        self.assertEqual(disp_p, "/home/user/documents/projects/Project-A")

    def test_list_directory(self):
        data = list_directory("")
        self.assertIn("projects", data['folders'])
        self.assertIn("photos", data['folders'])
        self.assertIn("reports", data['folders'])
        
        files_names = [f['name'] for f in data['files']]
        self.assertIn("README.md", files_names)
        self.assertIn("config.json", files_names)

    def test_get_file_info(self):
        info = get_file_info("README.md")
        self.assertEqual(info['name'], "README.md")
        self.assertEqual(info['path'], "/home/user/documents/README.md")
        self.assertFalse(info['is_dir'])
        self.assertNotEqual(info['hash'], "")

    def test_create_and_delete_folder(self):
        new_folder_name = "temp_test_folder"
        path = create_folder("", new_folder_name)
        self.assertEqual(path, new_folder_name)
        
        # Verify exists
        real_new_folder = os.path.join(Config.ROOT_PATH, new_folder_name)
        self.assertTrue(os.path.isdir(real_new_folder))
        
        # Delete
        delete_items([new_folder_name])
        self.assertFalse(os.path.exists(real_new_folder))

if __name__ == '__main__':
    unittest.main()
