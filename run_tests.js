import subprocess
result = subprocess.run(
  ['python', '-m', 'pytest', '-p', 'no:cacheprovider', '-q'],
  capture_output=True, text=True, cwd='C:\\Users\\Vidhya\\OneDrive\\Documents\\HeritageVault'
)
print('STDOUT:')
print(result.stdout)
print('STDERR:')
print(result.stderr)