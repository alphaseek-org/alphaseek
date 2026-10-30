"""Names shared by the server and the executor-side services."""

# Checkpoints must outlive a training run. The cache deletes the objects of an application that is
# destroyed, unregistered or missing, so they live under a placeholder application that is
# registered once and never run or unregistered.
CHECKPOINT_PREFIX_APP = "sr1-models"
