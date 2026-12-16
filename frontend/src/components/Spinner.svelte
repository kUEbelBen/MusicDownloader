<script lang="ts">
  let { size = 16 }: { size?: number } = $props()
</script>

<i style="width:{size}px;height:{size}px"></i>

<style>
  i {
    display: block;
    flex-shrink: 0;
    border-radius: 50%;
    border: 2px solid currentColor;
    border-right-color: transparent;
    animation: spin 0.8s linear infinite;
  }

  @keyframes spin {
    to {
      transform: rotate(360deg);
    }
  }
</style>
