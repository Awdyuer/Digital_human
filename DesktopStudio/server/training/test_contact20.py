"""Keep the 11-frame objective and gradients intact with small decode batches."""
import unittest
import torch
from torch import nn

class SmallDecoder(nn.Module):
    def __init__(self):
        super().__init__()
        self.weight=nn.Parameter(torch.tensor([.7,-1.3]))
        self.calls=[]
    def decode_features(self,features,audio):
        self.calls.append(len(audio))
        return ((features+audio)*self.weight).sin()

class ContactSchedule(unittest.TestCase):
    def test_split_decoding_preserves_loss_and_gradients_across_boundaries(self):
        from train20 import decode_sequence
        torch.manual_seed(3)
        decoder=SmallDecoder()
        latent=torch.randn(1,2,requires_grad=True)
        audio=torch.randn(11,2)
        values=[]
        for n in (11,4):
            decoder.calls.clear()
            decoder.zero_grad()
            latent.grad=None
            out=decode_sequence(decoder,(latent,),audio,n)
            self.assertEqual(tuple(out.shape),(11,2))
            error=out.square().mean()+.6*out.diff(dim=0).abs().mean()+.3*out.diff(n=2,dim=0).square().mean()
            error.backward()
            self.assertLessEqual(max(decoder.calls),n)
            values.append((out.detach(),latent.grad.clone(),decoder.weight.grad.clone()))
        for a,b in zip(*values):
            torch.testing.assert_close(a,b,rtol=2e-5,atol=1e-6)
if __name__=='__main__':unittest.main()
